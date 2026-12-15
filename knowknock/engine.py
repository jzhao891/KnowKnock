"""Shared local persistence layer. No network calls."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

KINDS = {"question", "knowledge", "observation", "hypothesis", "insight", "application"}
ORIGINS = {"human", "source", "ai", "co-created"}
STATUSES = {"unverified", "supported", "disputed", "rejected"}


class ConflictError(Exception):
    pass


class Garden:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("KNOWKNOCK_DB", str(Path.home() / ".knowknock" / "knowknock.db"))).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _node(db, node_id):
        row = db.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
        if row is None:
            raise KeyError(node_id)
        return dict(row)

    @staticmethod
    def _revision(db, node, actor):
        db.execute("INSERT INTO revisions(node_id,version,snapshot,actor) VALUES (?,?,?,?)",
                   (node["id"], node["version"], json.dumps(node, ensure_ascii=False), actor))

    def _create(self, db, title, body="", kind="question", origin="human", status="unverified", actor="human"):
        node_id = str(uuid.uuid4())
        db.execute("INSERT INTO nodes(id,title,body,kind,origin,status) VALUES (?,?,?,?,?,?)",
                   (node_id, title.strip(), body, kind, origin, status))
        node = self._node(db, node_id)
        self._revision(db, node, actor)
        return node

    def create(self, **fields):
        with self.transaction() as db:
            return self._create(db, **fields)

    def get(self, node_id):
        with self.transaction() as db:
            return self._node(db, node_id)

    def _update(self, db, node_id, expected_version, changes, actor="human"):
        allowed = {"title", "body", "kind", "status", "archived"}
        if not changes or not set(changes) <= allowed:
            raise ValueError("Invalid update fields")
        if self._node(db, node_id)["version"] != expected_version:
            raise ConflictError("Node has changed; reload before editing")
        if "title" in changes:
            changes = dict(changes, title=changes["title"].strip())
        fields = ", ".join(k + "=?" for k in changes)
        db.execute("UPDATE nodes SET " + fields + ", version=version+1, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                   (*changes.values(), node_id))
        node = self._node(db, node_id)
        self._revision(db, node, actor)
        return node

    def update(self, node_id, expected_version, changes, actor="human"):
        with self.transaction() as db:
            return self._update(db, node_id, expected_version, changes, actor)

    def _connect(self, db, source_id, target_id, relation="related to", rationale=""):
        edge_id = str(uuid.uuid4())
        for nid in (source_id, target_id):
            if self._node(db, nid)["archived"]:
                raise ValueError("Cannot link archived nodes")
        db.execute("INSERT INTO edges(id,source_id,target_id,relation,rationale) VALUES (?,?,?,?,?)",
                   (edge_id, source_id, target_id, relation.strip(), rationale))
        return dict(db.execute("SELECT * FROM edges WHERE id=?", (edge_id,)).fetchone())

    def connect(self, **fields):
        with self.transaction() as db:
            return self._connect(db, **fields)

    def synthesize(self, parents, title, body="", origin="human"):
        parents = list(dict.fromkeys(parents))
        if len(parents) < 2:
            raise ValueError("Synthesis requires at least two distinct parents")
        with self.transaction() as db:
            node = self._create(db, title, body, kind="insight", origin=origin)
            for parent in parents:
                self._connect(db, node["id"], parent, "derived from")
            return node

    def graph(self, query=""):
        with self.transaction() as db:
            pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            nodes = [dict(r) for r in db.execute(
                "SELECT * FROM nodes WHERE archived=0 AND (title LIKE ? ESCAPE '\\' OR body LIKE ? ESCAPE '\\') ORDER BY created_at,id",
                (pattern, pattern))]
            ids = {n["id"] for n in nodes}
            edges = [dict(r) for r in db.execute("SELECT * FROM edges") if r["source_id"] in ids and r["target_id"] in ids]
            positions = [dict(r) for r in db.execute("SELECT * FROM positions") if r["node_id"] in ids]
            return {"nodes": nodes, "edges": edges, "positions": positions}

    def history(self, node_id):
        with self.transaction() as db:
            return [dict(r) for r in db.execute("SELECT * FROM revisions WHERE node_id=? ORDER BY version", (node_id,))]

    def propose(self, operations):
        if not isinstance(operations, list) or not operations:
            raise ValueError("A proposal requires operations")
        pid = str(uuid.uuid4())
        with self.transaction() as db:
            db.execute("INSERT INTO proposals(id,payload) VALUES (?,?)", (pid, json.dumps(operations, ensure_ascii=False)))
        return pid

    def review(self, proposal_id, approve=False):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            if row is None:
                raise KeyError(proposal_id)
            if row["status"] != "pending":
                raise ConflictError("Proposal already reviewed")
            results = []
            aliases = {}
            if approve:
                for op in json.loads(row["payload"]):
                    action = op["action"]
                    fields = dict(op["fields"])
                    if action == "create":
                        alias = fields.pop("alias", None)
                        if alias and alias in aliases:
                            raise ValueError("Duplicate proposal alias")
                        if fields.get("origin", "ai") not in {"ai", "co-created", "source"}:
                            raise ValueError("AI proposal cannot claim human authorship")
                        fields.setdefault("origin", "ai")
                        fields["actor"] = "human-approved-ai"
                        node = self._create(db, **fields)
                        if alias:
                            aliases[alias] = node["id"]
                        results.append(node)
                    elif action == "connect":
                        for key in ("source_id", "target_id"):
                            fields[key] = aliases.get(fields[key], fields[key])
                        results.append(self._connect(db, **fields))
                    elif action == "update":
                        fields["actor"] = "human-approved-ai"
                        results.append(self._update(db, **fields))
                    else:
                        raise ValueError("Unknown proposal action: " + action)
            db.execute("UPDATE proposals SET status=? WHERE id=?", ("approved" if approve else "rejected", proposal_id))
            return results
