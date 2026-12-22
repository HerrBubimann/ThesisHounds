"""Relational evidence and leased jobs. Runtime uses RAM; file stores are test/operator tools.

This is not the assessment authorization store. Callers must enforce ACL and embargo.
No unencrypted production persistence is activated by this module.
"""

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from app.assessments.evidence_graph import EvidenceGraph
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError


class EvidenceStore:
    def __init__(self, path=":memory:"):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA busy_timeout=5000")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > 1:
            self.db.close()
            raise ValueError("Unsupported evidence database version")
        if version == 0:
            sql = (Path(__file__).parent / "migrations/001_evidence.sql").read_text("utf-8")
            try:
                self.db.executescript(
                    "BEGIN IMMEDIATE;\n" + sql + "\nPRAGMA user_version=1; COMMIT;"
                )
            except Exception:
                if self.db.in_transaction:
                    self.db.rollback()
                self.db.close()
                raise

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise

    def close(self):
        with self.lock:
            self.db.close()

    def put_graph(self, graph):
        graph = EvidenceGraph.model_validate(graph.model_dump())
        payload = graph.model_dump_json()
        with self.transaction() as db:
            old = db.execute(
                "SELECT payload FROM graph_version WHERE case_id=? AND id=?",
                (graph.case_id, graph.id),
            ).fetchone()
            if old:
                if old[0] != payload:
                    raise LLMError(409, "IMMUTABLE_GRAPH_CONFLICT")
                return
            db.execute(
                "INSERT INTO graph_version VALUES (?,?,?,?,?,?)",
                (
                    graph.case_id,
                    graph.id,
                    graph.document_hash,
                    graph.extraction_id,
                    graph.schema_version,
                    payload,
                ),
            )
            for span in graph.spans:
                db.execute(
                    "INSERT INTO source_span VALUES (?,?,?,?)",
                    (graph.case_id, graph.id, span.id, span.model_dump_json()),
                )
            for entity in graph.entities:
                db.execute(
                    "INSERT INTO entity VALUES (?,?,?,?,?)",
                    (graph.case_id, graph.id, entity.id, entity.type, entity.model_dump_json()),
                )
            for relation in graph.relations:
                db.execute(
                    "INSERT INTO relation VALUES (?,?,?,?,?,?)",
                    (
                        graph.case_id,
                        graph.id,
                        relation.id,
                        relation.from_id,
                        relation.to_id,
                        relation.model_dump_json(),
                    ),
                )

    def graph(self, case_id, graph_id):
        with self.lock:
            row = self.db.execute(
                "SELECT payload FROM graph_version WHERE case_id=? AND id=?", (case_id, graph_id)
            ).fetchone()
        if row is None:
            raise LLMError(404, "EVIDENCE_NOT_FOUND")
        return EvidenceGraph.model_validate_json(row[0])

    def enqueue(
        self,
        case_id,
        module,
        versions,
        *,
        mandatory=True,
        dependencies=(),
        max_attempts=2,
        deadline=None,
    ):
        if not case_id or not module or not 1 <= max_attempts <= 5:
            raise ValueError("Invalid review job")
        input_hash = content_digest(versions)
        key = content_digest([case_id, module, input_hash])
        job_id = key[:40]
        deadline = deadline if deadline is not None else time.time() + 600
        with self.transaction() as db:
            existing = db.execute("SELECT * FROM review_job WHERE idempotency_key=?", (key,))
            row = existing.fetchone()
            if row:
                if (
                    bool(row["mandatory"]),
                    json.loads(row["dependencies"]),
                    row["max_attempts"],
                ) != (mandatory, list(dependencies), max_attempts):
                    raise LLMError(409, "JOB_CONTRACT_CONFLICT")
                return row["id"]
            for dependency in dependencies:
                if (
                    db.execute(
                        "SELECT 1 FROM review_job WHERE case_id=? AND id=?", (case_id, dependency)
                    ).fetchone()
                    is None
                ):
                    raise ValueError("Unknown or cross-case job dependency")
            # Dependencies already exist, so adding a new node cannot create a cycle.
            db.execute(
                "INSERT INTO review_job (case_id,id,module,input_hash,idempotency_key,mandatory,"
                "dependencies,max_attempts,deadline) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    case_id,
                    job_id,
                    module,
                    input_hash,
                    key,
                    mandatory,
                    json.dumps(list(dependencies)),
                    max_attempts,
                    deadline,
                ),
            )
        return job_id

    def claim(self, case_id, job_id, *, clock=None, lease_seconds=600):
        clock = time.time() if clock is None else clock
        if not 0 < lease_seconds <= 3600:
            raise ValueError("Invalid lease")
        with self.transaction() as db:
            row = db.execute(
                "SELECT * FROM review_job WHERE case_id=? AND id=?", (case_id, job_id)
            ).fetchone()
            if not row:
                raise LLMError(404, "JOB_NOT_FOUND")
            if row["state"] not in {"QUEUED", "RUNNING"} or (
                row["state"] == "RUNNING" and row["lease_until"] > clock
            ):
                return None
            if row["deadline"] <= clock or row["attempts"] >= row["max_attempts"]:
                db.execute(
                    "UPDATE review_job SET state='FAILED', reason='DEADLINE_OR_ATTEMPTS' "
                    "WHERE case_id=? AND id=?",
                    (case_id, job_id),
                )
                return None
            for dependency in json.loads(row["dependencies"]):
                state = db.execute(
                    "SELECT state FROM review_job WHERE case_id=? AND id=?", (case_id, dependency)
                ).fetchone()[0]
                if state in {"FAILED", "SKIPPED", "NOT_APPLICABLE"}:
                    db.execute(
                        "UPDATE review_job SET state='SKIPPED',reason='DEPENDENCY_FAILED' "
                        "WHERE case_id=? AND id=?",
                        (case_id, job_id),
                    )
                    return None
                if state != "SUCCEEDED":
                    return None
            token = str(uuid4())
            db.execute(
                "UPDATE review_job SET state='RUNNING', attempts=attempts+1,"
                "lease_until=?,claim_token=? WHERE case_id=? AND id=?",
                (min(clock + lease_seconds, row["deadline"]), token, case_id, job_id),
            )
            return token

    def finish(self, case_id, job_id, token, result_hash, *, error="", transient=False, clock=None):
        clock = time.time() if clock is None else clock
        with self.transaction() as db:
            row = db.execute(
                "SELECT * FROM review_job WHERE case_id=? AND id=?", (case_id, job_id)
            ).fetchone()
            if not row or row["claim_token"] != token:
                raise LLMError(409, "STALE_JOB_CLAIM")
            if row["state"] == "SUCCEEDED" and row["result_hash"] == result_hash and not error:
                return  # Idempotent replay, no duplicate durable effect.
            if row["state"] != "RUNNING" or row["lease_until"] <= clock:
                raise LLMError(409, "STALE_JOB_CLAIM")
            state = (
                "QUEUED"
                if error
                and transient
                and row["attempts"] < row["max_attempts"]
                and clock < row["deadline"]
                else "FAILED"
                if error
                else "SUCCEEDED"
            )
            db.execute(
                "UPDATE review_job SET state=?,reason=?,result_hash=?,lease_until=NULL "
                "WHERE case_id=? AND id=?",
                (state, error, result_hash, case_id, job_id),
            )

    def coverage(self, case_id):
        with self.lock:
            rows = [
                dict(r)
                for r in self.db.execute(
                    "SELECT id,module,mandatory,state,reason,attempts FROM review_job "
                    "WHERE case_id=? "
                    "ORDER BY module,id",
                    (case_id,),
                )
            ]
        required = [r for r in rows if r["mandatory"]]
        terminal = {"SUCCEEDED", "FAILED", "SKIPPED", "NOT_APPLICABLE"}
        return {
            "jobs": rows,
            "status": "COMPLETED"
            if required and all(r["state"] == "SUCCEEDED" for r in required)
            else "PARTIAL",
            "disposition_ratio": sum(r["state"] in terminal for r in required) / len(required)
            if required
            else None,
            "successful_ratio": sum(r["state"] == "SUCCEEDED" for r in required) / len(required)
            if required
            else None,
        }

    def verification(self, case_id, graph_id, events):
        with self.transaction() as db:
            existing = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT payload FROM verification_event WHERE case_id=? AND graph_id=? "
                    "ORDER BY sequence",
                    (case_id, graph_id),
                )
            ]
            if existing:
                # Rows written before the additive gate_stage field are compared normalized.
                if _normalized_events(existing) != _normalized_events(events):
                    raise LLMError(409, "IMMUTABLE_VERIFICATION_CONFLICT")
                return
            for i, event in enumerate(events, 1):
                db.execute(
                    "INSERT INTO verification_event VALUES (?,?,?,?,?)",
                    (case_id, graph_id, i, event["finding_id"], json.dumps(event)),
                )

    def append_decision(self, case_id, entry, expected_revision):
        value = dict(entry)
        claimed_hash = value.pop("integrity_sha256")
        if content_digest(value) != claimed_hash:
            raise LLMError(409, "LEDGER_INTEGRITY_FAILED")
        with self.transaction() as db:
            previous = db.execute(
                "SELECT revision,hash FROM decision_event WHERE case_id=? "
                "ORDER BY revision DESC LIMIT 1",
                (case_id,),
            ).fetchone()
            revision, previous_hash = (previous[0], previous[1]) if previous else (0, None)
            if (
                expected_revision != revision
                or entry["sequence"] != revision + 1
                or (entry["previous_sha256"] != previous_hash)
            ):
                raise LLMError(409, "REVIEW_REVISION_CONFLICT")
            db.execute(
                "INSERT INTO decision_event VALUES (?,?,?,?,?)",
                (case_id, revision + 1, previous_hash, claimed_hash, json.dumps(entry)),
            )

    def decision_head(self, case_id) -> tuple[int, str | None]:
        """Revision and hash of the last stored ledger entry, ``(0, None)`` without entries."""
        with self.lock:
            row = self.db.execute(
                "SELECT revision,hash FROM decision_event WHERE case_id=? "
                "ORDER BY revision DESC LIMIT 1",
                (case_id,),
            ).fetchone()
        return (row[0], row[1]) if row else (0, None)

    def delete_case(self, case_id):
        # Explicit lifecycle deletion, separate from append-only review operations.
        with self.transaction() as db:
            for statement in (
                "DELETE FROM verification_event WHERE case_id=?",
                "DELETE FROM relation WHERE case_id=?",
                "DELETE FROM entity WHERE case_id=?",
                "DELETE FROM source_span WHERE case_id=?",
                "DELETE FROM graph_version WHERE case_id=?",
                "DELETE FROM review_job WHERE case_id=?",
                "DELETE FROM decision_event WHERE case_id=?",
            ):
                db.execute(statement, (case_id,))


def _normalized_events(events) -> list[dict]:
    from app.assessments.contracts import VerificationEvent

    return [VerificationEvent.model_validate(event).model_dump() for event in events]
