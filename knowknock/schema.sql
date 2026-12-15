PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS nodes (
 id TEXT PRIMARY KEY,
 title TEXT NOT NULL CHECK(length(trim(title)) > 0),
 body TEXT NOT NULL DEFAULT '',
 kind TEXT NOT NULL CHECK(kind IN ('question','knowledge','observation','hypothesis','insight','application')),
 origin TEXT NOT NULL CHECK(origin IN ('human','source','ai','co-created')),
 status TEXT NOT NULL DEFAULT 'unverified' CHECK(status IN ('unverified','supported','disputed','rejected')),
 version INTEGER NOT NULL DEFAULT 1,
 archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS edges (
 id TEXT PRIMARY KEY,
 source_id TEXT NOT NULL REFERENCES nodes(id),
 target_id TEXT NOT NULL REFERENCES nodes(id),
 relation TEXT NOT NULL CHECK(length(trim(relation)) > 0),
 rationale TEXT NOT NULL DEFAULT '',
 CHECK(source_id <> target_id),
 UNIQUE(source_id,target_id,relation)
);
CREATE INDEX IF NOT EXISTS edges_target ON edges(target_id);
CREATE TABLE IF NOT EXISTS sources (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, locator TEXT NOT NULL, excerpt TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS node_sources (
 node_id TEXT NOT NULL REFERENCES nodes(id),
 source_id TEXT NOT NULL REFERENCES sources(id),
 PRIMARY KEY(node_id,source_id)
);
CREATE TABLE IF NOT EXISTS revisions (
 id INTEGER PRIMARY KEY, node_id TEXT NOT NULL REFERENCES nodes(id),
 version INTEGER NOT NULL, snapshot TEXT NOT NULL, actor TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(node_id,version)
);
CREATE TABLE IF NOT EXISTS positions (
 view_id TEXT NOT NULL DEFAULT 'default', node_id TEXT NOT NULL REFERENCES nodes(id),
 x REAL NOT NULL, y REAL NOT NULL, PRIMARY KEY(view_id,node_id)
);
CREATE TABLE IF NOT EXISTS proposals (
 id TEXT PRIMARY KEY, payload TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
PRAGMA user_version = 1;
