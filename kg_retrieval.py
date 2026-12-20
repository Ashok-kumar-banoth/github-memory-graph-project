"""Issue document ranking with lexical, TF-IDF, graph and RRF baselines."""
from collections import Counter
import math
import re
from kg_core import issue

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.casefold())

def documents(graph):
    return {s: " ".join([r["title"], r.get("body", ""), r["opened_by"],
                      *r.get("assignees", [r.get("assigned_to") or ""]),
                      *(c["user"]+" "+c["text"] for c in r.get("comments", []))])
            for s,r in graph.records.items()}

def rank(graph, query, anchor=None, hops=4):
    docs = documents(graph)
    counts = {s: Counter(tokens(t)) for s,t in docs.items()}
    q = Counter(tokens(query))
    df = Counter(t for c in counts.values() for t in c)
    idf = {t: math.log((1+len(docs))/(1+df[t]))+1 for t in df.keys() | q.keys()}
    def cosine(c):
        dot = sum(c[t]*q[t]*idf[t]**2 for t in q)
        norm = math.sqrt(sum((v*idf[t])**2 for t,v in c.items()) *
                         sum((v*idf[t])**2 for t,v in q.items()))
        return dot/norm if norm else 0
    distances, paths = graph.neighborhood(anchor, hops) if anchor else ({},{})
    proximity = {str(n): 1/(1+d) for n,d in distances.items() if str(n) in docs and d>0}
    scores = {"keyword": {s: sum(min(c[t],q[t]) for t in q) for s,c in counts.items()},
              "tfidf": {s: cosine(c) for s,c in counts.items()}, "graph": proximity}
    rankings = {m: sorted((s for s,v in sc.items() if v>0 and s!=str(anchor)),
                          key=lambda s:(-sc[s],s)) for m,sc in scores.items()}
    fused = Counter()
    for m in ("tfidf", "graph"):
        for i,s in enumerate(rankings[m],1):
            fused[s] += 1/(60+i)
    rankings["hybrid"] = sorted(fused,key=lambda s:(-fused[s],s))
    return rankings, paths
