"""Seeded round trips through the real Streamlit renderer and HPC CLI parser."""

import asyncio
import random
import string
from html.parser import HTMLParser
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from app.api.hpc import HPCJobRequest, _get_hpc
from app.llm.errors import LLMError
from app.security.access_control import Principal, current_principal
from app.services.hpc_job_service import HPCJobRecord, HPCJobService
from fastapi import FastAPI, Request
from streamlit.testing.v1 import AppTest

from frontend.report_export import draft_html
from infrastructure.scripts.hpc_run import build_parser


def _render_cards(samples):
    from frontend.s1_view import _finding_card

    for sample in samples:
        _finding_card(
            {
                "description": sample,
                "rationale": "reason " + sample,
                "certainty_reason": sample,
                "module": "synthetic",
                "relevance": "test",
                "evidence_certainty": "test",
            }
        )


def test_finding_card_keeps_untrusted_text_literal():
    fragments = [
        "![image](https://example.invalid/pixel)",
        "[link](https://example.invalid)",
        "[run](javascript:alert(1))",
        ":red[warning]",
        '<img src="https://example.invalid">',
        "body\n\n# Heading",
        "\u202ereversed\u202c",
    ]
    rng = random.Random(301)
    samples = fragments + [" ".join(rng.choices(fragments, k=4)) for _ in range(32)]
    app = AppTest.from_function(_render_cards, args=(samples,)).run(timeout=15)
    assert not app.exception
    values = [element.value for element in app.text]
    assert values[::4] == samples
    assert values[2::4] == ["reason " + sample for sample in samples]
    assert values[3::4] == ["Belegsicherheit: " + sample for sample in samples]
    assert not app.markdown


def test_hpc_requires_process_for_all_demo_permission_combinations():
    app = FastAPI()
    service = HPCJobService()
    app.state.runtime = SimpleNamespace(hpc=service)
    request = Request({"type": "http", "app": app})
    rights = ("read", "review", "delete", "process")
    for mask in range(1 << len(rights)):
        permissions = frozenset(right for i, right in enumerate(rights) if mask & (1 << i))
        token = current_principal.set(Principal("synthetic", permissions=permissions))
        try:
            if "process" in permissions:
                assert _get_hpc(request) is service
            else:
                with pytest.raises(LLMError) as error:
                    _get_hpc(request)
                assert error.value.status_code == 403
        finally:
            current_principal.reset(token)


def test_hpc_request_round_trips_through_spawn_arguments(monkeypatch):
    spawn = AsyncMock(side_effect=OSError("synthetic stop before spawn"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    service = HPCJobService()
    parser = build_parser()
    rng = random.Random(302)
    alphabet = string.ascii_letters + string.digits

    async def check():
        for i in range(128):
            request = HPCJobRequest(
                engine=rng.choice(["ollama", "vllm", "magnitude"]),
                models=[
                    rng.choice(alphabet)
                    + "".join(rng.choices(alphabet + "._:/@+-", k=rng.choice([0, 17, 127])))
                    for _ in range(rng.randint(1, 10))
                ],
                prompts=rng.choice([None, "_--keep-remote", "./--engine-bin", "p" + "-" * 255]),
                gpu=rng.choice(["none", "v100", "v100x4", "a100"]),
                time_limit=rng.choice(["00:05", "1-12:34:56", "01:00:00"]),
                cpus=rng.randint(1, 64),
                mem=str(rng.randint(1, 999)) + rng.choice(["", "K", "M", "G", "T"]),
                repeats=rng.randint(1, 20),
            )
            record = HPCJobRecord(job_id=str(i), **request.model_dump())
            service.records[record.job_id] = record
            spawn.reset_mock()
            await service._run(record.job_id)
            spawn.assert_awaited_once()
            argv = spawn.await_args.args[2:]
            assert argv[0] == "infer"
            parsed = parser.parse_args(argv)
            expected = request.model_dump()
            expected["time"] = expected.pop("time_limit")
            assert {key: getattr(parsed, key) for key in expected} == expected
            assert parsed.keep_remote is False
            assert parsed.engine_bin is parsed.model_path is parsed.seed_config is None

    asyncio.run(check())


def test_exported_html_carries_an_effective_policy_before_any_content():
    """The policy text alone is not enough: only a CSP meta element in the head has an effect."""
    found = []

    class Head(HTMLParser):
        def handle_starttag(self, tag, attrs):
            found.append((tag, dict(attrs)))

    Head().feed(draft_html("<img src=x>", title="<b>", finalized=False))
    tags = [tag for tag, _ in found]
    policy = next(
        i
        for i, (tag, attrs) in enumerate(found)
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy"
    )
    assert found[policy][1]["content"].startswith("default-src 'none'")
    assert policy < tags.index("title") < tags.index("body")
    assert not {"script", "img", "b", "link", "iframe"} & set(tags)
