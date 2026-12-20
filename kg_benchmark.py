"""Frozen authored fixture evaluation; no independent annotations or real-world claims."""
import json
import math
import platform
import statistics
import time
from pathlib import Path
from kg_core import Graph, issue, digest
from kg_retrieval import rank

FIXTURE = Path(__file__).resolve().parent/"benchmark_fixture.json"

def prf(pred, gold):
    tp = len(pred & gold)
    p = tp/len(pred) if pred else 0
    r = tp/len(gold) if gold else 0
    return {"precision":p,"recall":r,"f1":2*p*r/(p+r) if p+r else 0,
            "tp":tp,"fp":len(pred-gold),"fn":len(gold-pred)}

def metrics(ranking, gold, k=3):
    hits = [int(s in gold) for s in ranking[:k]]
    return {"precision":sum(hits)/k, "recall":sum(hits)/len(gold),
            "mrr":next((1/i for i,x in enumerate(hits,1) if x),0),
            "ndcg":sum(x/math.log2(i+1) for i,x in enumerate(hits,1))/
                   sum(1/math.log2(i+1) for i in range(1,min(k,len(gold))+1))}

def evaluate():
    fixture=json.loads(FIXTURE.read_text(encoding="utf-8"))
    g=Graph()
    for r in fixture["records"]: g.upsert(r)
    gold={tuple(t) for t in fixture["gold_relations"]}
    pred={(str(t.head),t.relation,str(t.tail)) for t in g.facts}
    entity_gold={n for a,_,b in gold for n in (a,b)}
    # Compare original endpoint-only graph semantics: later relations overwrite earlier ones.
    collapsed={(a,b):(a,r,b) for a,r,b in sorted(pred, key=lambda t: t[1])}
    rows=[]
    for q in fixture["queries"]:
        anchor=issue(*q["anchor"])
        rankings,_=rank(g,q["text"],anchor)
        relevant={"issue:"+s for s in q["relevant"]}
        rows.append({"anchor":str(anchor),"query":q["text"],"relevant":sorted(relevant),
                     "rankings":rankings,
                     "metrics":{m:metrics(r,relevant) for m,r in rankings.items()} if relevant else {},
                     "empty_result":{m:not r for m,r in rankings.items()} if not relevant else {}})
    averages={m:{metric:round(statistics.mean(row["metrics"][m][metric] for row in rows if row["metrics"]),6)
                 for metric in ("precision","recall","mrr","ndcg")}
              for m in rows[0]["rankings"]}
    path_results=[]
    for q in fixture["paths"]:
        d,p=g.neighborhood(issue(*q["from"]),4)
        target=issue(*q["to"])
        explanation=g.explain(p.get(target,()))
        path_results.append({"expected":q["distance"],"actual":d.get(target),
                             "evidence":explanation, "supported":all(e["evidence"] for e in explanation)})
    scale=[]
    for n in (100,1000,5000):
        h=Graph()
        records=[{"repo":"scale/test","issue_id":i,"opened_by":f"u{i%50}","assigned_to":f"u{(i+1)%50}",
                  "title":f"Issue {i}","body":f"See #{i-1}" if i>1 else ""} for i in range(1,n+1)]
        t=time.perf_counter()
        for r in records: h.upsert(r)
        ingest=(time.perf_counter()-t)*1000
        t=time.perf_counter()
        changes=sum(h.upsert(r) for r in records)
        replay=(time.perf_counter()-t)*1000
        changed=dict(records[-1],assigned_to="replacement")
        t=time.perf_counter(); h.upsert(changed); update=(time.perf_counter()-t)*1000
        timings=[]
        for _ in range(10):
            t=time.perf_counter(); h.neighborhood(issue("scale/test",n),2)
            timings.append((time.perf_counter()-t)*1000)
        scale.append({"issues":n,"nodes":len(h.adj),"triples":len(h.facts),"ingest_ms":ingest,
                      "replay_ms":replay,"replay_changes":changes,"update_ms":update,
                      "median_2hop_ms":statistics.median(timings),"consistent":h.validate()})
    return {"platform":platform.platform(),"python":platform.python_version(),"fixture_hash":digest(fixture),
            "relations":prf(pred,gold),"entities":prf({str(n) for n in g.adj},entity_gold),
            "endpoint_collapsed":prf(set(collapsed.values()),gold),
            "false_relations":sorted(pred-gold),"missed_relations":sorted(gold-pred),
            "evidence_count":sum(map(len,g.facts.values())),"consistent":g.validate(),
            "retrieval_at_3":averages,"queries":rows,"paths":path_results,
            "path_correct":sum(r["expected"]==r["actual"] for r in path_results),
            "scale":scale}
