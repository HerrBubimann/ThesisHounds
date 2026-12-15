import asyncio

import pytest
from app.assessments.schemas import AssessmentRequest, HumanReviewSubmission
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import LLMGateway
from app.security.access_control import Principal, current_principal
from app.workflows.assessment_workflow import AssessmentWorkflow

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission


def workflow(tmp_path):
    settings = Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path)
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": AssessmentProvider()}, config.policy)
    return AssessmentWorkflow(settings, gateway, config)


def test_new_evidence_route_cannot_bypass_embargo_or_case_acl_SEC_01_SEC_02(tmp_path):
    async def run():
        service = workflow(tmp_path)
        key = service.create(
            AssessmentRequest(work_type="PA1", profile_id="pa1-example", profile_confirmed=True)
        )["id"]
        service.start_ai(key)
        await service.tasks[key]
        with pytest.raises(LLMError) as embargo:
            service.scientific_evidence(key)
        assert embargo.value.status_code == 409
        token = current_principal.set(Principal("other", permissions=frozenset({"read"})))
        try:
            for case in [key, "nonexistent"]:
                with pytest.raises(LLMError) as denied:
                    service.scientific_evidence(case)
                assert denied.value.status_code == 404
        finally:
            current_principal.reset(token)
        await service.close()

    asyncio.run(run())


def test_changed_scientific_snapshot_or_ledger_blocks_release_SEC_03_SEC_04(tmp_path):
    async def run():
        service = workflow(tmp_path)
        for target in ["scientific", "ledger"]:
            key = service.create(
                AssessmentRequest(work_type="PA1", profile_id="pa1-example", profile_confirmed=True)
            )["id"]
            service.start_ai(key)
            await service.tasks[key]
            service.submit_human(key, HumanReviewSubmission(**human_submission()))
            record = service.records[key]
            if target == "scientific":
                record.scientific_review["semantic_truth_verified"] = True
            else:
                record.decision_ledger[-1]["actor"] = "tampered"
            with pytest.raises(LLMError) as blocked:
                service.release_ai(key)
            assert blocked.value.status_code == 409 and not record.ai_released
        await service.close()

    asyncio.run(run())


def test_restart_is_fail_closed_and_never_implicitly_releases_SEC_08(tmp_path):
    async def run():
        service = workflow(tmp_path)
        key = service.create(
            AssessmentRequest(work_type="PA1", profile_id="pa1-example", profile_confirmed=True)
        )["id"]
        service.start_ai(key)
        await service.tasks[key]
        await service.close()
        restarted = workflow(tmp_path)
        with pytest.raises(LLMError) as denied:
            restarted.scientific_evidence(key)
        assert denied.value.status_code == 404
        await restarted.close()

    asyncio.run(run())
