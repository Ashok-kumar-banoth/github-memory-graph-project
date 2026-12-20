"""Compare deterministic results against committed observation; ignore machine timing."""
import json
import sys

def stable(r):
    return {k: ([{a:b for a,b in item.items() if not a.endswith("_ms")} for item in v]
                if k=="scale" else v)
            for k,v in r.items() if k not in {"platform","python"}}

if __name__=="__main__":
    a,b=(stable(json.load(open(p,encoding="utf-8"))) for p in sys.argv[1:])
    if a!=b:
        print("Mismatched sections:",[k for k in a if a[k]!=b.get(k)])
        raise SystemExit(1)
    print("All deterministic benchmark sections reproduced.")
