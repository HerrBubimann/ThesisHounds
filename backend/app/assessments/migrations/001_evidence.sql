-- Additive, transactional SQLite foundation. No migration of volatile RAM is implied.
CREATE TABLE IF NOT EXISTS graph_version (
 case_id TEXT NOT NULL, id TEXT NOT NULL, document_hash TEXT NOT NULL,
 extraction_id TEXT NOT NULL, schema_version TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,id)
);
CREATE TABLE IF NOT EXISTS source_span (
 case_id TEXT NOT NULL, graph_id TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,graph_id,id),
 FOREIGN KEY(case_id,graph_id) REFERENCES graph_version(case_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS entity (
 case_id TEXT NOT NULL, graph_id TEXT NOT NULL, id TEXT NOT NULL, type TEXT NOT NULL,
 payload TEXT NOT NULL, PRIMARY KEY(case_id,graph_id,id),
 FOREIGN KEY(case_id,graph_id) REFERENCES graph_version(case_id,id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS entity_type ON entity(case_id,graph_id,type);
CREATE TABLE IF NOT EXISTS relation (
 case_id TEXT NOT NULL, graph_id TEXT NOT NULL, id TEXT NOT NULL,
 from_id TEXT NOT NULL, to_id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,graph_id,id),
 FOREIGN KEY(case_id,graph_id,from_id) REFERENCES entity(case_id,graph_id,id),
 FOREIGN KEY(case_id,graph_id,to_id) REFERENCES entity(case_id,graph_id,id)
);
CREATE TABLE IF NOT EXISTS review_job (
 case_id TEXT NOT NULL, id TEXT NOT NULL, module TEXT NOT NULL, input_hash TEXT NOT NULL,
 idempotency_key TEXT NOT NULL UNIQUE, mandatory INTEGER NOT NULL,
 dependencies TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'QUEUED'
 CHECK(state IN ('QUEUED','RUNNING','SUCCEEDED','FAILED','SKIPPED','NOT_APPLICABLE')),
 attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
 deadline REAL NOT NULL, lease_until REAL, claim_token TEXT, reason TEXT NOT NULL DEFAULT '',
 result_hash TEXT, PRIMARY KEY(case_id,id)
);
CREATE TABLE IF NOT EXISTS verification_event (
 case_id TEXT NOT NULL, graph_id TEXT NOT NULL, sequence INTEGER NOT NULL,
 finding_id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,graph_id,sequence),
 FOREIGN KEY(case_id,graph_id) REFERENCES graph_version(case_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS decision_event (
 case_id TEXT NOT NULL, revision INTEGER NOT NULL, previous_hash TEXT, hash TEXT NOT NULL,
 payload TEXT NOT NULL, PRIMARY KEY(case_id,revision)
);
CREATE TRIGGER IF NOT EXISTS immutable_graph BEFORE UPDATE ON graph_version
 BEGIN SELECT RAISE(ABORT,'immutable graph'); END;
CREATE TRIGGER IF NOT EXISTS immutable_span BEFORE UPDATE ON source_span
 BEGIN SELECT RAISE(ABORT,'immutable source span'); END;
CREATE TRIGGER IF NOT EXISTS immutable_entity BEFORE UPDATE ON entity
 BEGIN SELECT RAISE(ABORT,'immutable entity'); END;
CREATE TRIGGER IF NOT EXISTS immutable_relation BEFORE UPDATE ON relation
 BEGIN SELECT RAISE(ABORT,'immutable relation'); END;
CREATE TRIGGER IF NOT EXISTS immutable_verification BEFORE UPDATE ON verification_event
 BEGIN SELECT RAISE(ABORT,'append-only verification'); END;
CREATE TRIGGER IF NOT EXISTS immutable_decision BEFORE UPDATE ON decision_event
 BEGIN SELECT RAISE(ABORT,'append-only decision'); END;
