# Grounded Knowledge Graph
Offline, provenance-aware engineering case study for GitHub issue collaboration.
Python 3.11+ standard library only; no API, model download, database server or credentials.
The original two-issue fixture and report are retained. The original NetworkX scripts in
`src/` are historical coursework (not used by the new engine); the old entry points now
run the replacement query and interactive explorer.

## Quick start (PowerShell or shell)
```powershell
python -m unittest discover -v
python -m kg benchmark --output reproduced.json
python -m kg_reproduce linux_benchmark.json reproduced.json
python -m kg ingest benchmark_fixture.json --db graph.sqlite
python -m kg ingest benchmark_fixture.json --db graph.sqlite
python -m kg query --db graph.sqlite --repo lab/atlas --issue 1 --text "login session"
python app.py --db graph.sqlite
```
Open http://127.0.0.1:8765; select an entity, hop depth and optional relation filter.
Click nodes and expand evidence. The second ingestion changes zero snapshots.
`python main.py` reproduces the original fixture's developer-to-issue query with all
parallel relations intact. The local explorer is read-only and not intended for public deployment.
Stop with Ctrl+C.

## Architecture
```mermaid
flowchart LR
 A[Issue JSON snapshots] --> B[Schema + explicit mention extractor]
 B --> C[Canonical typed entities]
 C --> D[Triple to evidence-set index]
 B --> E[Transactional SQLite snapshots]
 E --> D
 D --> F[Adjacency + BFS / PageRank]
 A --> G[Keyword / TF-IDF]
 F --> H[Graph ranking + RRF]
 G --> H
 F --> I[Evidence paths + local explorer]
 H --> I
```
See [design and evaluation](DESIGN.md) for precise metrics, assumptions,
complexity, failure cases and interview questions. [Raw benchmark](linux_benchmark.json)
includes per-query rankings, exact path evidence, and scaling measurements.

## Data contract
Records have positive integer issue_id, title, opened_by, optional repo (owner/name,
defaults to demo/project), assigned_to or assignees, body and comments with user/text.
A snapshot is a complete replacement for that issue, not a patch. Use only fictional or
authorized data. No live API ingestion: external pagination and rate-limit handling are
out of scope. A new snapshot supersedes current facts; historical versions are not retained.
