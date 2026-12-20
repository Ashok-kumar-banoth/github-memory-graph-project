import copy
import json
import tempfile
import unittest
from pathlib import Path
from kg_core import Graph, issue, developer, Entity, Triple, extract
from kg_store import ingest, load
from kg_retrieval import rank
from kg_benchmark import evaluate, metrics
from kg_web import render

def fixture():
    return {"repo":"a/b","issue_id":1,"title":"Login","opened_by":"Ada","assigned_to":"BOB",
            "comments":[{"user":"@Bob","text":"See #2"},{"user":"bob","text":"Again"}],
            "body":"[component:Auth]"}

class GraphTests(unittest.TestCase):
    def setUp(self):
        self.r=fixture(); self.g=Graph(); self.g.upsert(self.r)
    def test_parallel(self):
        self.assertIn(Triple(developer("bob"),"assigned_to",issue("a/b",1)),self.g.facts)
        self.assertIn(Triple(developer("bob"),"commented_on",issue("a/b",1)),self.g.facts)
    def test_evidence_dedup(self):
        t=Triple(developer("bob"),"commented_on",issue("a/b",1))
        self.assertEqual(len(self.g.facts[t]),2)
    def test_login_resolution(self):
        self.assertEqual(developer("@BOB"),developer(" bob "))
    def test_repo_scope(self):
        self.assertNotEqual(issue("a/b",1),issue("c/d",1))
    def test_schema(self):
        with self.assertRaises(ValueError): Triple(developer("a"),"references",issue("a/b",1))
    def test_invalid_identity(self):
        for n in (0,-1,True,"1"):
            with self.subTest(n=n),self.assertRaises(ValueError): issue("a/b",n)
    def test_idempotent(self):
        self.assertFalse(self.g.upsert(copy.deepcopy(self.r)))
        self.assertTrue(self.g.validate())
    def test_reassignment(self):
        self.g.upsert(dict(self.r,assigned_to="Cal"))
        self.assertNotIn(Triple(developer("bob"),"assigned_to",issue("a/b",1)),self.g.facts)
        self.assertIn(Triple(developer("bob"),"commented_on",issue("a/b",1)),self.g.facts)
        self.assertTrue(self.g.validate())
    def test_remove_comments(self):
        self.g.upsert(dict(self.r,comments=[]))
        self.assertNotIn(issue("a/b",2),self.g.adj)
        self.assertTrue(self.g.validate())
    def test_invalid_update_is_atomic(self):
        before=copy.deepcopy(self.g.facts)
        with self.assertRaises(ValueError): self.g.upsert(dict(self.r,assigned_to="invalid login"))
        self.assertEqual(before,self.g.facts)
    def test_snapshot_copy(self):
        self.r["comments"].clear()
        self.assertTrue(self.g.validate())
    def test_tamper_detection(self):
        self.g.facts[next(iter(self.g.facts))].clear()
        self.assertFalse(self.g.validate())
    def test_hop_limit(self):
        d,p=self.g.neighborhood(developer("ada"),1)
        self.assertNotIn(issue("a/b",2),d)
        d,p=self.g.neighborhood(developer("ada"),2)
        self.assertEqual(d[issue("a/b",2)],2)
        self.assertEqual(len(self.g.explain(p[issue("a/b",2)])),2)
    def test_directed(self):
        d,_=self.g.neighborhood(issue("a/b",1),2,directed=True)
        self.assertNotIn(developer("ada"),d)
    def test_relation_filter(self):
        d,_=self.g.neighborhood(issue("a/b",1),1,{"references"})
        self.assertEqual(set(d),{issue("a/b",1),issue("a/b",2)})
    def test_unknown(self):
        self.assertEqual(self.g.neighborhood(developer("unknown")),({},{}))
    def test_bad_hops(self):
        with self.assertRaises(ValueError): self.g.neighborhood(developer("ada"),7)
    def test_pagerank(self):
        self.assertAlmostEqual(sum(self.g.pagerank().values()),1)
    def test_cross_reference(self):
        _,_,facts=extract(dict(self.r,body="See other/repo#2"))
        self.assertIn(Triple(issue("a/b",1),"references",issue("other/repo",2)),facts)
    def test_self_reference(self):
        _,_,facts=extract(dict(self.r,body="See #1"))
        self.assertNotIn(Triple(issue("a/b",1),"references",issue("a/b",1)),facts)
    def test_rank(self):
        self.g.upsert(dict(self.r,issue_id=2,title="Refresh login"))
        rankings,_=rank(self.g,"login",issue("a/b",1))
        for r in rankings.values(): self.assertNotIn(str(issue("a/b",1)),r)
        self.assertEqual(rankings["graph"],["issue:a/b#2"])
    def test_metrics(self):
        m=metrics(["a","b"],{"b"},3)
        self.assertEqual(m["mrr"],.5); self.assertEqual(m["recall"],1)
    def test_database(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db.sqlite"
            self.assertEqual(ingest(p,[self.r]),1)
            self.assertEqual(ingest(p,[self.r]),0)
            self.assertEqual(ingest(p,[dict(self.r,assigned_to="Cal")]),1)
            h=load(p); self.assertTrue(h.validate())
            self.assertIn(developer("cal"),h.adj)
    def test_db_invalid_batch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db.sqlite"; ingest(p,[self.r])
            with self.assertRaises(ValueError): ingest(p,[dict(self.r,assigned_to="Cal"),dict(self.r,issue_id=0)])
            self.assertIn(developer("bob"),load(p).adj)
    def test_html_escape(self):
        self.g.upsert(dict(self.r,comments=[{"user":"Bob","text":"<script>alert(1)</script>"}]))
        h=render(self.g,str(issue("a/b",1)),'<script>',2)
        self.assertNotIn("<script>",h)
        self.assertIn("&lt;script&gt;",h)
    def test_fixture(self):
        report=evaluate()
        self.assertTrue(report["consistent"])
        self.assertEqual(report["path_correct"],4)
        self.assertEqual(report["relations"]["tp"],43)
        self.assertEqual(report["relations"]["fp"],1)
        self.assertTrue(all(s["consistent"] and not s["replay_changes"] for s in report["scale"]))
