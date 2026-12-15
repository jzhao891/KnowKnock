import sqlite3
import tempfile
import unittest
from pathlib import Path
from knowknock.engine import Garden, ConflictError


class GardenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.g = Garden(Path(self.tmp.name) / "test.db")

    def test_revision_and_conflict(self):
        n = self.g.create(title="Seed")
        self.g.update(n["id"], 1, {"body": "New thought"})
        self.assertEqual(len(self.g.history(n["id"])), 2)
        with self.assertRaises(ConflictError):
            self.g.update(n["id"], 1, {"title": "Stale edit"})

    def test_synthesis_preserves_parents(self):
        a = self.g.create(title="A")
        b = self.g.create(title="B")
        c = self.g.synthesize([a["id"], b["id"]], "C")
        self.assertEqual(c["kind"], "insight")
        self.assertEqual(len(self.g.graph()["nodes"]), 3)
        self.assertEqual(len(self.g.graph()["edges"]), 2)

    def test_proposal_approval(self):
        p = self.g.propose([
            {"action": "create", "fields": {"title": "Candidate", "alias": "a"}},
            {"action": "create", "fields": {"title": "Evidence", "alias": "b"}},
            {"action": "connect", "fields": {"source_id": "b", "target_id": "a", "relation": "supports"}}
        ])
        self.assertEqual(self.g.graph()["nodes"], [])
        self.g.review(p, approve=True)
        self.assertEqual(len(self.g.graph()["nodes"]), 2)
        self.assertEqual(len(self.g.graph()["edges"]), 1)
        with self.assertRaises(ConflictError):
            self.g.review(p, approve=True)

    def test_failed_proposal_is_atomic(self):
        p = self.g.propose([
            {"action": "create", "fields": {"title": "Candidate"}},
            {"action": "invalid", "fields": {}}
        ])
        with self.assertRaises(ValueError):
            self.g.review(p, approve=True)
        self.assertEqual(self.g.graph()["nodes"], [])

    def test_reject(self):
        p = self.g.propose([{"action": "create", "fields": {"title": "No"}}])
        self.g.review(p)
        self.assertEqual(self.g.graph()["nodes"], [])

    def test_invalid_edge_and_title(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.g.create(title=" ")
        a = self.g.create(title="A")
        with self.assertRaises(sqlite3.IntegrityError):
            self.g.connect(source_id=a["id"], target_id=a["id"])

    def test_search_and_archive(self):
        a = self.g.create(title="100%")
        self.g.create(title="Other")
        self.assertEqual(len(self.g.graph("%")["nodes"]), 1)
        self.g.update(a["id"], 1, {"archived": 1})
        self.assertEqual(len(self.g.graph()["nodes"]), 1)
