"""Security & boundary tests for the 3-gate quality filter and post-ledger prose routes."""

from __future__ import annotations

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import BASE, assessment, human_submission


def test_quality_filter_and_prose_routes_enforce_embargo_acl_and_snapshot_integrity(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        # Embargoed before release: ALL new routes return HTTP 409 with no-store & zero leakage.
        for method, suffix, body in (
            ("GET", "/quality-filter", None),
            ("GET", "/prose-draft", None),
            ("POST", "/prose-draft", {"use_ai_texter": False}),
            (
                "POST",
                "/prose-draft/revisions",
                {"expected_revision": 0, "updated_text": "x", "rationale": "y"},
            ),
        ):
            res = (
                client.get(path + suffix)
                if method == "GET"
                else client.post(path + suffix, json=body)
            )
            assert res.status_code == 409, suffix
            assert "AI_EMBARGO_MARKER" not in res.text
            assert res.headers["cache-control"].startswith("no-store")

        # Tampering with sealed quality_filter blocks release (409 integrity failure).
        assert client.post(path + "/human-review", json=human_submission()).is_success
        service = app.state.runtime.assessments
        service.records[key].quality_filter["automatic_grade_effect"] = True
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 409
        assert not service.records[key].ai_released

        # Foreign ACL receives uniform 404 on new routes.
        service.access.assignments[key] = frozenset({"other-reviewer"})
        for suffix in ("/quality-filter", "/prose-draft"):
            assert client.get(path + suffix).status_code == 404


def test_ai_texter_honors_restricted_privacy_policy_and_manual_only_stays_blocked(tmp_path):
    with assessment(tmp_path, release=True) as (_, client, path, _, provider):
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        for row in client.get(path + "/comparison").json()["criteria"]:
            assert client.post(
                path + "/decisions",
                json={
                    "criterion_id": row["criterion_id"],
                    "include_ai_finding": False,
                    "conclusion": "Menschliche Feststellung",
                    "rationale": "Menschliche Begründung",
                    "resolution": "KEEP_HUMAN",
                },
            ).is_success
        calls_before = len(provider.contexts)
        # 1. Default-OFF feature flag enable_prose_drafter=False blocks AI texter (403)
        #    without fallback and falls back deterministically with fallback=True (0 LLM calls).
        res_off = client.post(
            path + "/prose-draft",
            json={"use_ai_texter": True, "fallback_to_deterministic": False},
        )
        assert res_off.status_code == 403
        assert len(provider.contexts) == calls_before
        res_fb = client.post(
            path + "/prose-draft",
            json={"use_ai_texter": True, "fallback_to_deterministic": True},
        )
        assert res_fb.status_code == 200
        assert res_fb.json()["mode"] == "DETERMINISTIC_FALLBACK"
        assert "AI_PROSE_DRAFTER_DISABLED_DEFAULT_OFF" in res_fb.json()["warnings"]
        assert len(provider.contexts) == calls_before

        # 2. Even if enable_prose_drafter=True, PolicyEngine blocks RESTRICTED human ledger
        #    on DEVELOPMENT models (403 -> zero model calls).
        service = client.app.state.runtime.assessments
        service.config.limits = service.config.limits.model_copy(
            update={"enable_prose_drafter": True}
        )
        res = client.post(
            path + "/prose-draft",
            json={"use_ai_texter": True, "fallback_to_deterministic": False},
        )
        assert res.status_code == 403
        assert len(provider.contexts) == calls_before

    # MANUAL_ONLY never enables AI quality-filter or AI prose-draft routes (0 LLM calls).
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        key = client.post(
            BASE,
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": "MANUAL_ONLY",
            },
        ).json()["id"]
        mpath = BASE + "/" + key
        assert client.post(mpath + "/human-review", json=human_submission()).is_success
        assert client.get(mpath + "/quality-filter").status_code == 409
        assert client.get(mpath + "/prose-draft").status_code == 409
        assert client.post(mpath + "/prose-draft", json={"use_ai_texter": True}).status_code == 403
        for cid in ("literature", "methodology", "structure"):
            assert client.post(
                mpath + "/decisions",
                json={
                    "criterion_id": cid,
                    "include_ai_finding": False,
                    "conclusion": "Rein menschlich",
                    "rationale": "Begründung",
                },
            ).is_success
        # Human draft revision still works cleanly in MANUAL_ONLY without any LLM calls!
        rev = client.post(
            mpath + "/prose-draft/revisions",
            json={
                "expected_revision": 0,
                "updated_text": "Rein menschlich überarbeiteter Gutachtenentwurf.",
                "rationale": "Abschlussredaktion",
                "edited_sections": ["summary"],
            },
        )
        assert rev.status_code == 200
        assert app.state.runtime.assessments.records[key].budget.calls == 0
