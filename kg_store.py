"""Transactional offline source checkpoint; graph is rebuilt from authoritative snapshots."""
from contextlib import closing
import json
import sqlite3
from kg_core import extract, Graph

def ingest(path, records):
    prepared = [(s,v,json.dumps(r,ensure_ascii=False,sort_keys=True))
                for r in records for s,v,_ in [extract(r)]]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS snapshots (source TEXT PRIMARY KEY, hash TEXT NOT NULL, payload TEXT NOT NULL)")
        before = db.total_changes
        db.executemany("INSERT INTO snapshots VALUES (?,?,?) ON CONFLICT(source) DO UPDATE SET hash=excluded.hash,payload=excluded.payload WHERE hash != excluded.hash",prepared)
        return db.total_changes-before

def load(path):
    g = Graph()
    with closing(sqlite3.connect(path)) as db:
        for source, version, payload in db.execute("SELECT source,hash,payload FROM snapshots ORDER BY source"):
            record = json.loads(payload)
            s,v,_ = extract(record)
            if (s,v)!=(source,version):
                raise ValueError("snapshot integrity failure")
            g.upsert(record)
    return g
