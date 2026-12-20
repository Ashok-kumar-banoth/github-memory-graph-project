"""Local-only HTML explorer; no network services, untrusted text always escaped."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from urllib.parse import parse_qs, urlsplit
import math
from kg_retrieval import rank

def render(graph, selected="", query="", hops=2, relation=""):
    nodes={str(n):n for n in graph.adj}
    anchor=nodes.get(selected)
    allowed={relation} if relation else None
    distances,paths=graph.neighborhood(anchor,hops,allowed) if anchor else ({},{})
    # Bound drawing size; exact evidence remains accessible below.
    visible=sorted(distances,key=lambda n:(distances[n],str(n)))[:35]
    coords={n:(350+270*math.cos(2*math.pi*i/max(1,len(visible))),
               290+220*math.sin(2*math.pi*i/max(1,len(visible)))) for i,n in enumerate(visible)}
    svg=['<svg viewBox="0 0 700 580" role="img" aria-label="Neighborhood graph" style="width:100%;max-height:530px">']
    edges=sorted({t for n in visible for t in graph.adj[n]
                  if t.head in coords and t.tail in coords and (allowed is None or t.relation in allowed)})
    for t in edges:
        x,y=coords[t.head]; a,b=coords[t.tail]
        svg.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="#64748b" stroke-width="1.5"><title>{escape(str(t.head)+" → "+t.relation+" → "+str(t.tail))}</title></line>')
    for n,(x,y) in coords.items():
        color={"issue":"#2563eb","developer":"#047857","component":"#a16207"}[n.kind]
        from urllib.parse import urlencode
        href="?"+urlencode({"node":str(n),"q":query,"hops":hops,"relation":relation})
        svg.append(f'<a href="{escape(href)}"><circle cx="{x}" cy="{y}" r="9" fill="{color}"/><text x="{x}" y="{y+22}" text-anchor="middle" font-size="10">{escape(n.key)}</text></a>')
    svg.append("</svg>")
    options="".join(f'<option value="{escape(n)}" {"selected" if n==selected else ""}>{escape(n)}</option>' for n in sorted(nodes))
    filters="".join(f'<option {"selected" if r==relation else ""}>{r}</option>' for r in ("opened_issue","assigned_to","commented_on","references","affects"))
    evidence=[]
    for t in edges:
        details="".join(f'<li>{escape(e.source)} · {escape(e.field)}: {escape(e.excerpt)} <small>({e.method}, {e.confidence}; SHA-256 {e.snapshot_hash[:12]}…)</small></li>' for e in sorted(graph.facts[t]))
        evidence.append(f'<details><summary>{escape(str(t.head))} → {escape(t.relation)} → {escape(str(t.tail))}</summary><ul>{details}</ul></details>')
    rankings,_=rank(graph,query,anchor,hops) if anchor else ({},{})
    ranked="".join(f'<section><h3>{escape(m)}</h3><ol>'+''.join(f'<li>{escape(s)}</li>' for s in values[:5])+'</ol></section>' for m,values in rankings.items())
    path_html="".join(f'<li>{escape(str(n))}: '+ " · ".join(escape(str(t.head)+" → "+t.relation+" → "+str(t.tail)) for t in paths[n])+"</li>" for n in visible if n!=anchor)
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Grounded Knowledge Graph</title>
<style>body{{font:16px system-ui;margin:auto;max-width:1100px;padding:24px;color:#172033;background:#f8fafc}}h1{{font-size:30px}}form,article{{padding:18px;background:white;border:1px solid #dbe3ee;border-radius:10px;margin:16px 0}}select,input,button{{font:inherit;padding:8px;margin:4px;max-width:100%}}button{{background:#172033;color:white;border:0;border-radius:6px}}summary{{cursor:pointer;padding:8px}}small{{color:#64748b}}.ranks{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}</style>
<h1>Grounded Knowledge Graph</h1><p>{len(graph.adj)} entities · {len(graph.facts)} typed relationships · {len(graph.sources)} source snapshots</p>
<form><label>Start entity <select name="node"><option value="">Select entity</option>{options}</select></label>
<label>Hops <input type="number" name="hops" min="0" max="4" value="{hops}"></label><label>Relationship <select name="relation"><option value="">All</option>{filters}</select></label>
<label>Search text <input name="q" value="{escape(query)}"></label><button>Explore</button></form>
<article><h2>Neighborhood</h2><p>Click a node to explore. Blue: issue; green: developer; amber: component. Showing {len(visible)} of {len(distances)} reachable entities. Traversal may follow edges in reverse; arrows in evidence show observed direction.</p>{''.join(svg)}</article>
<article><h2>Relationship evidence</h2>{''.join(evidence) or '<p>Select an entity to see evidence.</p>'}</article>
<article><h2>Shortest relationship paths</h2><ul>{path_html}</ul></article>
<article><h2>Retrieval comparison</h2><p>Ranking uses all relationship types; the neighborhood filter affects visualization only.</p><div class="ranks">{ranked}</div></article></html>'''

def serve(graph, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u=urlsplit(self.path)
            if u.path!="/":
                self.send_error(404); return
            q=parse_qs(u.query)
            try:
                body=render(graph,q.get("node",[""])[0],q.get("q",[""])[0][:500],
                            min(4,max(0,int(q.get("hops",["2"])[0]))),q.get("relation",[""])[0])
            except ValueError:
                self.send_error(400); return
            data=body.encode("utf-8")
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
    print(f"Local explorer: http://127.0.0.1:{port}",flush=True)
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        server.serve_forever()
