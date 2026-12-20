# Design, evaluation and interview notes

## Audit and motivation
Original commit c921a52: two synthetic issues, loader, NetworkX DiGraph, redundant
dedup pass, direct predecessor query, Matplotlib and Streamlit. A developer assigned to
an issue who also commented loses the assignment because DiGraph stores one edge per
ordered endpoint pair. No dependencies manifest, notebooks, benchmark or CI. Original
report and fixture retained; legacy tracked Python caches and Word lock file remain; the new ignore file prevents future additions.

## Representation and guarantees
A typed directed triple (head, relation, tail) is the edge identity. Multiple relations
between identical endpoints are distinct; repeated statements aggregate separate
evidence records keyed by source identity, field path, exact excerpt, source snapshot
SHA-256 and extraction method. The score 1.0 for structured and 0.8 for explicit mention
is a fixed heuristic, NOT a calibrated probability. Developer IDs case-fold and remove
a leading @; issue IDs incorporate repository, and components are repo-scoped. No fuzzy
merging, rename resolution or cross-forge identity linking.
The schema checks domain/range for all five predicates. The extractor recognizes
structured author, assignee and commenter fields, literal issue references (#n or
owner/repo#n) and explicit [component:name] markers. It does not infer dependencies,
ownership or causal claims from free prose. A field path is a locator in a local
snapshot, not a live URL. Comments use the snapshot array index, not a durable GitHub
comment ID. Source hashes identify exact canonical JSON values.

Graph upsert validates before mutation, removes previous contributions from that source,
and attaches current evidence; identical snapshots are no-ops. SQLite stores snapshots
transactionally (primary key source, content hash) and reloads the graph on startup.
A newer input replaces an older snapshot in caller order; out-of-order feeds are not
supported and no temporal history or conflict arbitration is claimed. Multiple assignees
are allowed; a replacement assignment does not mean a previous assignment was false.
Validation independently reconstructs expected graph indexes from snapshots.
This checks integrity, not external truth. Unsupported paths produce no answer.

## Algorithms
Adjacency indexes are keyed by typed entities. BFS uses a queue and a visited distance
map; O(V+E) worst-case time and O(V) auxiliary space ignoring sort tie-break costs.
The first discovered path is shortest in edge count; ties are deterministic sorted
triples. Default traversal permits reverse edges for collaboration exploration,
but the path always displays original edge orientation. Directed and relation filters
are available in the API. A connected path is not proof of logical entailment or causality.
PageRank uses distinct directed outgoing neighbors and distributes dangling mass
uniformly; O(I(V+E)) iterations. It is an optional diagnostic, not a retrieval boost
or measure of developer quality. Community detection and Neo4j are not justified here.

Keyword scores sum clipped query/document token counts. TF-IDF uses smoothed
idf=ln((N+1)/(df+1))+1 and cosine normalization. Graph ranks reachable issue nodes
by reciprocal hop distance, excluding the anchor; max depth four. Hybrid combines
TF-IDF and graph ranks with reciprocal rank fusion, sum 1/(60+rank).
All are local deterministic baselines, not semantic embeddings; no dense model or
trained ranker is claimed. The ranker returns positive matches and has no calibrated
answerability threshold; lexical distractors may rank for unanswerable queries.

## Evaluation protocol and observed results
Fictional 12-source corpus, 43 manually authored gold triples, 32 gold entities,
12 manually authored relevance queries (10 answerable, 2 no relevant targets),
4 manually specified path distances. Fixture and labels authored together, not an
independent or held-out test. No tuning or model training. All timings machine-dependent.
Precision = TP/(TP+FP); recall = TP/(TP+FN); F1 harmonic mean. Entity scoring is
canonical node set accuracy, not mention-level entity resolution accuracy.
Binary relevance metrics at k=3 (precision denominator 3 even for short lists,
recall all relevant IDs, reciprocal rank of first hit, nDCG log2 discount normalized
by ideal ordering). Macro-average only the 10 answerable queries; empty cases recorded
separately. Rankings exclude the anchor. Graph nodes are not treated as source documents
unless a source snapshot exists.

| Method | P@3 | R@3 | MRR@3 | nDCG@3 |
|---|---:|---:|---:|---:|
| Keyword | .467 | .867 | 1.000 | .894 |
| TF-IDF | .433 | .833 | 1.000 | .877 |
| Graph | .600 | 1.000 | 1.000 | 1.000 |
| Hybrid | .600 | 1.000 | 1.000 | 1.000 |

Typed relation extraction: 43 TP, 1 FP, 0 FN, F1 .989; entity F1 .985.
Endpoint collapse ablation (deterministic relation-order overwrite, not exact original
program): 40 TP, 1 FP, 3 FN, F1 .952. The original graph has more limited predicates.
The extra reference to #99 in a literal code/example context illustrates a false
positive and phantom issue node. Explicit references are not proof of active dependency.
Graph and hybrid tie on this tiny graph-friendly synthetic pilot; no superiority
on natural-language or real GitHub data can be inferred. Path distances match all
four labels, including disconnected abstention; every returned edge has evidence.
No LLM, narrative answer accuracy or human-rated grounding claim.

Synthetic workloads 100, 1000 and 5000 snapshots use deterministic chain references,
50 recurring developer identities, one reassignment, full replay and ten repeated
two-hop searches. Raw JSON reports counts, full ingest/replay wall time, changed-source
update time and median traversal latency. This is an in-memory workload, not distributed
database throughput or peak-memory profiling. CI compares deterministic outputs exactly,
excluding machine metadata and timings. Results are exploratory, not production SLAs.

## Interview prompts
* Why not a DiGraph? A triple key preserves assignment/comment parallel edges and
  evidence multiplicity without double-counting distinct facts.
* Why repository-scoped issue IDs? Number 1 in two repositories refers to different
  entities; case-normalized logins resolve simple aliases, not human identities.
* Why BFS rather than DFS? BFS finds minimum unweighted hops; DFS may find a longer
  path first. Explain directed traversal and how reverse hops differ from inference.
* Why store both evidence and source hash? Attribution and reproducibility; hash detects
  changed bytes but cannot establish truth. Explain snapshot supersession and transaction.
* Why hybrid? Lexical relevance and structural proximity differ. RRF joins rankings
  rather than incompatible raw score scales. Graph alone tied hybrid here.
* What would you improve? Independent annotated real permitted data, comment IDs,
  timestamp/version ordering, text span offsets, calibrated extraction, dense model,
  larger workloads and graph storage comparison only when justified.
