import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from app.assessments.evidence_graph import build_graph
from app.assessments.evidence_store import EvidenceStore
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError
from app.services.document_store import Document


def graph(case_id="case-a"):
    return build_graph(
        Document(
            document_id="synthetic",
            analysis_id=case_id,
            classification="PUBLIC",
            pages={1: "Synthetic text"},
            complete=True,
        )
    )


def test_additive_migration_and_reopen_preserve_legacy_rows_DATA_01(tmp_path):
    path = tmp_path / "evidence.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE legacy_findings (id TEXT, payload TEXT)")
        db.execute("INSERT INTO legacy_findings VALUES ('old','unknown provenance')")
    store = EvidenceStore(path)
    source = graph()
    store.put_graph(source)
    store.put_graph(source)
    store.close()
    reopened = EvidenceStore(path)
    assert reopened.graph(source.case_id, source.id) == source
    assert reopened.db.execute("SELECT payload FROM legacy_findings").fetchone()[0] == (
        "unknown provenance"
    )
    assert reopened.db.execute("PRAGMA user_version").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        reopened.db.execute("UPDATE graph_version SET payload='tampered'")
    reopened.close()


def test_migration_rollback_preserves_existing_database(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE legacy (value TEXT)")
        db.execute("INSERT INTO legacy VALUES ('retained')")
    original = Path.read_text

    def broken_sql(self, *args, **kwargs):
        return original(self, *args, **kwargs) + "\nINVALID SQL;"

    with patch.object(Path, "read_text", broken_sql), pytest.raises(sqlite3.Error):
        EvidenceStore(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT value FROM legacy").fetchone()[0] == "retained"
        assert db.execute("PRAGMA user_version").fetchone()[0] == 0
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='graph_version'").fetchone()


def test_store_and_sql_foreign_keys_reject_cross_case_references_SEC_02():
    store = EvidenceStore()
    first, second = graph(), graph("case-b")
    store.put_graph(first)
    store.put_graph(second)
    with pytest.raises(LLMError):
        store.graph("case-b", first.id)
    with pytest.raises(sqlite3.IntegrityError):
        store.db.execute(
            "INSERT INTO relation VALUES (?,?,?,?,?,?)",
            (first.case_id, first.id, "bad", first.entities[0].id, second.entities[0].id, "{}"),
        )
    store.delete_case(first.case_id)
    assert store.graph(second.case_id, second.id) == second
    store.close()


def test_atomic_claim_lease_crash_and_idempotent_completion_ORCH_03(tmp_path):
    path = tmp_path / "jobs.sqlite"
    store = EvidenceStore(path)
    job = store.enqueue("a", "review", {"document": "v1"}, deadline=100)
    assert store.enqueue("a", "review", {"document": "v1"}, deadline=100) == job
    other = EvidenceStore(path)
    with ThreadPoolExecutor(2) as pool:
        claims = list(
            pool.map(lambda s: s.claim("a", job, clock=1, lease_seconds=5), [store, other])
        )
    token = next(c for c in claims if c)
    assert sum(c is not None for c in claims) == 1
    new_token = other.claim("a", job, clock=7, lease_seconds=5)
    assert new_token and new_token != token
    with pytest.raises(LLMError):
        store.finish("a", job, token, content_digest("stale"), clock=8)
    digest = content_digest("same result")
    other.finish("a", job, new_token, digest, clock=8)
    other.finish("a", job, new_token, digest, clock=9)
    assert other.coverage("a")["successful_ratio"] == 1
    other.close()
    store.close()


def test_bounded_retry_deadline_and_mandatory_failure_ORCH_04():
    store = EvidenceStore()
    job = store.enqueue("a", "review", {"document": "v1"}, deadline=100)
    token = store.claim("a", job, clock=1, lease_seconds=10)
    store.finish("a", job, token, "", error="TRANSIENT", transient=True, clock=2)
    assert store.coverage("a")["jobs"][0]["state"] == "QUEUED"
    token = store.claim("a", job, clock=3, lease_seconds=10)
    store.finish("a", job, token, "", error="TRANSIENT", transient=True, clock=4)
    report = store.coverage("a")
    assert report["status"] == "PARTIAL"
    assert report["disposition_ratio"] == 1 and report["successful_ratio"] == 0
    assert store.claim("a", job, clock=5) is None
    expired = store.enqueue("a", "expired", {}, deadline=5)
    assert store.claim("a", expired, clock=6) is None
    dependent = store.enqueue("a", "dependent", {}, dependencies=[job], deadline=100)
    assert store.claim("a", dependent, clock=7) is None
    assert next(j for j in store.coverage("a")["jobs"] if j["id"] == dependent)["reason"] == (
        "DEPENDENCY_FAILED"
    )
    with pytest.raises(ValueError):
        store.enqueue("b", "foreign", {}, dependencies=[job])
    store.close()


def test_ledger_concurrency_hash_chain_and_stale_revision_UI_02():
    store = EvidenceStore()
    entry = {"sequence": 1, "previous_sha256": None, "content": "SYNTHETIC_HUMAN_DECISION"}
    entry["integrity_sha256"] = content_digest(entry)
    store.append_decision("a", entry, 0)
    with pytest.raises(LLMError):
        store.append_decision("a", entry, 0)
    tampered = {**entry, "content": "changed"}
    with pytest.raises(LLMError):
        store.append_decision("a", tampered, 1)
    with pytest.raises(sqlite3.IntegrityError):
        store.db.execute("UPDATE decision_event SET payload='changed'")
    row = store.db.execute("SELECT payload FROM decision_event WHERE case_id='a'").fetchone()
    assert json.loads(row[0]) == entry
    store.close()
