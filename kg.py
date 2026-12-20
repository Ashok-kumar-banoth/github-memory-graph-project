import argparse
import json
import logging
from pathlib import Path
from kg_core import Graph, issue
from kg_benchmark import evaluate
from kg_store import ingest, load

def read_records(path):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    return data["records"] if isinstance(data,dict) else data

def main():
    p=argparse.ArgumentParser(description="Grounded GitHub knowledge graph")
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("benchmark"); b.add_argument("--output")
    i=sub.add_parser("ingest"); i.add_argument("input"); i.add_argument("--db",default="graph.sqlite")
    for cmd in ("query","serve"):
        q=sub.add_parser(cmd); q.add_argument("--input",default="data/github_issues.json"); q.add_argument("--db")
        if cmd=="query":
            q.add_argument("--repo",default="demo/project"); q.add_argument("--issue",type=int,default=1)
            q.add_argument("--hops",type=int,default=2); q.add_argument("--text",default="")
        else: q.add_argument("--port",type=int,default=8765)
    args=p.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    if args.command=="benchmark":
        result=evaluate()
        out=json.dumps(result,indent=2,ensure_ascii=False)
        if args.output: Path(args.output).write_text(out+"\n",encoding="utf-8")
        else: print(out)
        return
    if args.command=="ingest":
        print(json.dumps({"changed":ingest(args.db,read_records(args.input))}))
        return
    g=load(args.db) if args.db else Graph()
    if not args.db:
        for r in read_records(args.input): g.upsert(r)
    if args.command=="serve":
        from kg_web import serve
        serve(g,args.port); return
    from kg_retrieval import rank
    anchor=issue(args.repo,args.issue)
    rankings,paths=rank(g,args.text,anchor,args.hops)
    print(json.dumps({"anchor":str(anchor),"rankings":rankings,
                      "paths":{str(n):g.explain(p) for n,p in paths.items() if p},
                      "status":"found" if paths else "unknown entity"},indent=2))
if __name__=="__main__": main()
