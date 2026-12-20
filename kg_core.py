"""Typed directed multigraph with per-source evidence and bounded traversal."""
from __future__ import annotations
from collections import defaultdict, deque
from dataclasses import dataclass, asdict
import hashlib
import json
import re

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()

@dataclass(frozen=True, order=True)
class Entity:
    kind: str
    key: str
    def __post_init__(self):
        if self.kind not in {"developer", "issue", "component"} or not self.key:
            raise ValueError("invalid entity")
    def __str__(self):
        return f"{self.kind}:{self.key}"

def developer(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", name.strip().lstrip("@")):
        raise ValueError("invalid GitHub login")
    return Entity("developer", name.strip().lstrip("@").casefold())

def issue(repo, number):
    if not isinstance(repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or type(number) is not int or number < 1:
        raise ValueError("invalid issue identity")
    return Entity("issue", f"{repo.casefold()}#{number}")

@dataclass(frozen=True, order=True)
class Triple:
    head: Entity
    relation: str
    tail: Entity
    def __post_init__(self):
        schema = {"opened_issue": ("developer", "issue"), "assigned_to": ("developer", "issue"),
                  "commented_on": ("developer", "issue"), "references": ("issue", "issue"),
                  "affects": ("issue", "component")}
        if schema.get(self.relation) != (self.head.kind, self.tail.kind):
            raise ValueError("invalid relation signature")

@dataclass(frozen=True, order=True)
class Evidence:
    source: str
    field: str
    excerpt: str
    snapshot_hash: str
    method: str
    confidence: float

def extract(record, default_repo="demo/project"):
    """Structured fields plus conservative explicit textual mention extraction."""
    repo = record.get("repo", default_repo)
    target = issue(repo, record["issue_id"])
    source = str(target)
    version = digest(record)
    facts = defaultdict(set)
    def add(h, r, t, field, excerpt, method="structured"):
        if not isinstance(excerpt, str):
            raise ValueError("evidence must be text")
        facts[Triple(h, r, t)].add(Evidence(source, field, excerpt, version, method,
                                             1.0 if method == "structured" else 0.8))
    title = record["title"]
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title required")
    add(developer(record["opened_by"]), "opened_issue", target, "opened_by", record["opened_by"])
    assignees = record.get("assignees", [record["assigned_to"]] if record.get("assigned_to") else [])
    if not isinstance(assignees, list):
        raise ValueError("assignees must be a list")
    for i, name in enumerate(assignees):
        field = f"assignees/{i}" if "assignees" in record else "assigned_to"
        add(developer(name), "assigned_to", target, field, name)
    comments = record.get("comments", [])
    if not isinstance(comments, list):
        raise ValueError("comments must be a list")
    texts = [("title", title), ("body", record.get("body", ""))]
    for i, c in enumerate(comments):
        add(developer(c["user"]), "commented_on", target, f"comments/{i}/user", c["user"])
        texts.append((f"comments/{i}/text", c["text"]))
    for field, txt in texts:
        if not isinstance(txt, str):
            raise ValueError("text required")
        # A reference is only a mention, never an inferred dependency or fix.
        for match in re.finditer(r"(?<![\w/#.-])(?:(?P<repo>[\w.-]+/[\w.-]+))?#(?P<n>[1-9]\d*)\b", txt):
            other = issue(match["repo"] or repo, int(match["n"]))
            if other != target:
                add(target, "references", other, field, match[0], "mention")
        for match in re.finditer(r"\[component:([a-zA-Z][\w-]*)\]", txt, re.I):
            add(target, "affects", Entity("component", repo.casefold()+"/"+match[1].casefold()),
                field, match[0], "mention")
    return source, version, facts

class Graph:
    def __init__(self):
        self.facts = {}
        self.sources = {}
        self.adj = defaultdict(set)
        self.records = {}
    def upsert(self, record):
        source, version, facts = extract(record)  # validate before touching graph
        if source in self.sources and self.sources[source][0] == version:
            return False
        if source in self.sources:
            for triple in self.sources[source][1]:
                remaining = {e for e in self.facts[triple] if e.source != source}
                if remaining:
                    self.facts[triple] = remaining
                else:
                    del self.facts[triple]
                    for node in {triple.head, triple.tail}:
                        self.adj[node].discard(triple)
                        if not self.adj[node]:
                            del self.adj[node]
        for triple, evidence in facts.items():
            self.facts.setdefault(triple, set()).update(evidence)
            self.adj[triple.head].add(triple)
            self.adj[triple.tail].add(triple)
        self.sources[source] = (version, set(facts))
        self.records[source] = json.loads(json.dumps(record))
        return True
    def neighborhood(self, start, hops=2, relations=None, directed=False):
        if not 0 <= hops <= 6:
            raise ValueError("hops must be 0..6")
        if start not in self.adj:
            return {}, {}
        paths = {start: ()}
        distances = {start: 0}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if distances[node] == hops:
                continue
            for edge in sorted(self.adj[node]):
                if relations is not None and edge.relation not in relations:
                    continue
                if directed and edge.head != node:
                    continue
                nxt = edge.tail if edge.head == node else edge.head
                if nxt not in paths:
                    paths[nxt] = paths[node] + (edge,)
                    distances[nxt] = distances[node] + 1
                    queue.append(nxt)
        return distances, paths
    def explain(self, path):
        return [{"head": str(t.head), "relation": t.relation, "tail": str(t.tail),
                 "evidence": [asdict(e) for e in sorted(self.facts[t])]} for t in path]
    def validate(self):
        # Re-extract from immutable source snapshots; verify evidence and indexes exactly.
        expected = defaultdict(set)
        adjacency = defaultdict(set)
        for source, record in self.records.items():
            s, v, facts = extract(record)
            if source != s or self.sources.get(s) != (v, set(facts)):
                return False
            for t, ev in facts.items():
                expected[t].update(ev)
                adjacency[t.head].add(t)
                adjacency[t.tail].add(t)
        return (dict(expected) == self.facts and dict(adjacency) == dict(self.adj)
                and set(self.sources) == set(self.records))
    def pagerank(self, iterations=50, damping=.85):
        """Directed PageRank on distinct outgoing neighbors with dangling redistribution."""
        nodes = sorted(self.adj)
        if not nodes:
            return {}
        outgoing = {n: {t.tail for t in self.adj[n] if t.head == n} for n in nodes}
        rank = dict.fromkeys(nodes, 1/len(nodes))
        for _ in range(iterations):
            base = (1-damping + damping*sum(rank[n] for n in nodes if not outgoing[n]))/len(nodes)
            nxt = dict.fromkeys(nodes, base)
            for n in nodes:
                for target in sorted(outgoing[n]):
                    nxt[target] += damping*rank[n]/len(outgoing[n])
            rank = nxt
        return rank
