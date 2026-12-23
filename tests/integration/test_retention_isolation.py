"""Retention: one case that cannot be erased never stops the others (synthetic cases)."""

import asyncio
import json
import logging
from datetime import timedelta

import pytest
from app.assessments.schemas import AssessmentRequest
from app.schemas.domain import RunRecord, now

from tests.fixtures.assessments import BASE, assessment
from tests.fixtures.providers import runtime

REQUEST = AssessmentRequest(work_type="PA1", profile_confirmed=True, profile_id="pa1-example")


def add_cases(app, count):
    return [app.assessments.create(REQUEST)["id"] for _ in range(count)]


def expire(app, *keys):
    limit = timedelta(seconds=app.config.limits.retention_seconds + 1)
    for key in keys:
        app.assessments.records[key].created_at -= limit


def set_retention(app, seconds):
    app.config.limits = app.config.limits.model_copy(update={"retention_seconds": seconds})


def add_finished_run(app, *, expired):
    age = timedelta(seconds=app.config.limits.retention_seconds + 1) if expired else timedelta()
    run = RunRecord(mode="D", document_id="synthetic-demo", criteria=["Methodik"])
    run.finished_at = now() - age
    app.runs[run.run_id], app.findings[run.run_id] = run, []
    app.access.create(run.run_id)
    app.store.create_demo(run.run_id)
    return run.run_id


def break_audit(app, monkeypatch, *blocked):
    """The audit refuses the given cases; without arguments it refuses everything."""
    record = app.audit.record

    def refuse(event):
        if not blocked or str(event.analysis_id) in blocked:
            raise PermissionError("PRIVATE_PATH_MARKER")
        record(event)

    monkeypatch.setattr(app.audit, "record", refuse)
    return lambda: monkeypatch.setattr(app.audit, "record", record)


def erased(app):
    path = app.audit.path
    rows = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    return [row["analysis_id"] for row in rows if row["action"] == "DELETE"]


@pytest.fixture
def app(tmp_path):
    value = runtime(tmp_path)
    yield value
    asyncio.run(value.close())


@pytest.mark.parametrize("position", [0, 1, 2])
def test_unauditable_case_is_kept_and_all_other_expired_cases_are_erased(
    app, monkeypatch, position
):
    keys = add_cases(app, 4)
    expire(app, *keys[:3])
    blocked = keys[position]
    others = [key for key in keys[:3] if key != blocked]
    repair = break_audit(app, monkeypatch, blocked)
    # The failure is still reported to the caller; only the other cases are no longer held back.
    with pytest.raises(PermissionError):
        app.cleanup()
    assert set(app.assessments.records) == {blocked, keys[3]}
    assert erased(app) == others
    repair()
    app.cleanup()
    assert set(app.assessments.records) == {keys[3]}
    assert erased(app) == [*others, blocked]


def test_without_any_audit_nothing_is_erased(app, monkeypatch):
    keys = add_cases(app, 3)
    expire(app, *keys)
    deleted = []
    monkeypatch.setattr(app.assessments.evidence_store, "delete_case", deleted.append)
    break_audit(app, monkeypatch)
    for _ in range(2):
        with pytest.raises(PermissionError):
            app.cleanup()
    assert list(app.assessments.records) == keys and deleted == []


def test_failed_evidence_erasure_keeps_only_that_case(app, monkeypatch):
    keys = add_cases(app, 2)
    expire(app, *keys)
    delete_case = app.assessments.evidence_store.delete_case

    def locked(key):
        if key == keys[0]:
            raise OSError("LOCKED")
        delete_case(key)

    monkeypatch.setattr(app.assessments.evidence_store, "delete_case", locked)
    with pytest.raises(OSError, match="LOCKED"):
        app.cleanup()
    assert list(app.assessments.records) == keys[:1]


def test_failed_case_does_not_hold_back_expired_demo_runs(app, monkeypatch):
    key = add_cases(app, 1)[0]
    expire(app, key)
    old, fresh = add_finished_run(app, expired=True), add_finished_run(app, expired=False)
    break_audit(app, monkeypatch)
    with pytest.raises(PermissionError):
        app.cleanup()
    assert list(app.runs) == [fresh] and not app.store.path(old).exists()


def test_locked_demo_run_file_does_not_hold_back_the_next_run(app, monkeypatch):
    first, second = (add_finished_run(app, expired=True) for _ in range(2))
    remove = app.store.remove

    def locked(run_id):
        if run_id == first:
            raise OSError("LOCKED")
        remove(run_id)

    monkeypatch.setattr(app.store, "remove", locked)
    with pytest.raises(OSError, match="LOCKED"):
        app.cleanup()
    assert list(app.runs) == [first] and not app.store.path(second).exists()


def test_background_retention_survives_a_broken_audit_and_shuts_down(tmp_path, monkeypatch, caplog):
    async def scenario():
        app = runtime(tmp_path)
        set_retention(app, 0.01)
        blocked, valid = add_cases(app, 2)
        repair = break_audit(app, monkeypatch, blocked)
        app.maintain()

        async def until(condition):
            for _ in range(1000):
                if condition():
                    return
                await asyncio.sleep(0.01)
            pytest.fail("Retention did not reach the expected state")

        await until(lambda: valid not in app.assessments.records and caplog.records)
        assert blocked in app.assessments.records and not app.maintenance.done()
        repair()
        # The same loop finishes the work by itself, without any request.
        await until(lambda: not app.assessments.records)
        assert sorted(erased(app)) == sorted([blocked, valid])

        set_retention(app, 3600)
        run_id = add_finished_run(app, expired=False)
        await app.close()
        assert not app.runs and not app.store.path(run_id).exists()

    with caplog.at_level(logging.WARNING):
        asyncio.run(scenario())
    # Operators see that and where it failed; never paths or content.
    assert "retention_erasure_failed" in caplog.text and "PermissionError" in caplog.text
    assert "PRIVATE_PATH_MARKER" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_shutdown_completes_while_the_audit_is_broken(tmp_path, monkeypatch):
    async def scenario():
        app = runtime(tmp_path)
        set_retention(app, 0.01)
        add_cases(app, 2)
        first, second = (add_finished_run(app, expired=False) for _ in range(2))
        break_audit(app, monkeypatch)
        remove = app.store.remove

        def locked(run_id):
            if run_id == first:
                raise OSError("LOCKED")
            remove(run_id)

        monkeypatch.setattr(app.store, "remove", locked)
        app.maintain()
        await asyncio.sleep(0.1)
        await app.close()
        assert app.maintenance.cancelled()
        assert not app.runs and not app.assessments.records
        assert not app.store.path(second).exists()

    asyncio.run(scenario())


def test_requests_still_fail_closed_until_the_operator_decides(tmp_path):
    """PI-12 is undecided: the isolation above must not open or close any request path."""
    with assessment(tmp_path / "store", release=False) as (api, client, path, key, _):
        app = api.state.runtime
        other = client.post(BASE, json=REQUEST.model_dump(mode="json")).json()["id"]
        expire(app, key)
        app.audit.path.unlink(missing_ok=True)
        app.audit.path.mkdir()  # an unwritable audit on every platform
        for route in (path, f"{BASE}/{other}"):
            assert client.get(route).status_code == 500
        assert key in app.assessments.records
        assert client.get("/health").is_success
        app.audit.path.rmdir()
        assert client.get(f"{BASE}/{other}").is_success
        assert client.get(path).status_code == 404
        assert erased(app) == [key]
