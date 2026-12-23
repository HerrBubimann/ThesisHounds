"""Gate 2b on long theses (synthetic text)."""

import asyncio
import json

from app.assessments.contracts import FindingState
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import (
    _gate2b_input_tokens,
    _select_counter_excerpts,
    run_gate2,
)
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.services.context_management import LocalContextIndex, pseudonymize_identity_headers

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import ScriptedP4Provider, make_funnel_document, make_s2_finding

run = asyncio.run
FILLER = "Die Auswertung der Daten beschreibt jedoch weitere Ergebnisse, Grenzen und Kontext. "


def test_gate2b_works_on_a_thesis_of_normal_length():
    """Sixty dense pages used to overflow the verifier window (422), so 2b never ran."""
    doc = make_funnel_document()
    pages = dict(doc.pages)
    for page in range(20, 80):
        pages[page] = f"{page} Abschnitt {page}\n\n" + "\n\n".join(
            FILLER * 10 + f"Absatz {page}-{i}." for i in range(5)
        )
    doc = doc.model_copy(update={"pages": pages})
    config = RuntimeConfig(CONFIG)
    provider = ScriptedP4Provider()
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    finding = make_s2_finding(
        "long",
        description="Keine Kreuzvalidierung trotz interner Datengrundlage.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    result = run(
        run_gate2(evaluate_gate1([finding], doc), doc, gateway, config, CallBudget(12, 60000))
    )
    checked = result.findings[0]
    assert checked.finding_state == FindingState.GATE2_VERIFIED, checked.certainty_reason
    scope = next(p for p in checked.provenance if p.get("stage") == "G2B")["search_scope"]
    assert scope["chunks_examined"] >= 3


class RecordingProvider(ScriptedP4Provider):
    def __init__(self):
        super().__init__()
        self.payloads = []

    async def complete(self, model, messages, *args, **kwargs):
        payload = json.loads(messages[-1]["content"])
        if "untrusted_excerpts" in payload:
            self.payloads.append(payload)
        return await super().complete(model, messages, *args, **kwargs)


def window_finding():
    return make_s2_finding(
        "window",
        description="Keine Kreuzvalidierung trotz interner Datengrundlage.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )


def checked(pages, *, full=False):
    doc = make_funnel_document().model_copy(update={"pages": pages})
    config = RuntimeConfig(CONFIG)
    provider = RecordingProvider()
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    gate1 = evaluate_gate1([window_finding()], doc)
    result = run(run_gate2(gate1, doc, gateway, config, CallBudget(12, 60000)))
    sent = provider.payloads if full else [p["untrusted_excerpts"] for p in provider.payloads]
    return result.findings[0], sent


def test_requests_that_fit_the_window_are_not_shortened():
    """The window fix only changes requests that used to fail with 422."""
    pages = dict(make_funnel_document().pages)
    pages[20] = "20 Abschnitt\n\n" + "\n\n".join(
        FILLER * 8 + f"Kreuzvalidierung Datensatz Absatz {i}." for i in range(5)
    )
    finding, (excerpts,) = checked(pages)
    assert finding.finding_state == FindingState.GATE2_VERIFIED
    assert sum(map(len, excerpts.values())) == 4373  # measured on ffd5c12


def test_document_without_other_text_keeps_its_current_status():
    """Characterization, not a target: whether an empty search may verify is a domain question."""
    finding, sent = checked({3: make_funnel_document().pages[3]})
    assert sent == [{}] and finding.finding_state == FindingState.GATE2_VERIFIED


def dense_pages(paragraph_chars, pages=2):
    """Pages of single paragraphs with an exact length, for steps of a few bytes."""
    content = dict(make_funnel_document().pages)
    for page in range(20, 20 + pages):
        content[page] = f"{page} Abschnitt {page}\n\n" + "\n\n".join(
            (f"Kreuzvalidierung Datensatz jedoch {page}-{i}. " + FILLER * 20)[: paragraph_chars - 1]
            + "."
            for i in range(5)
        )
    return content


def test_window_boundary_changes_only_requests_that_do_not_fit():
    """Walk across the limit in small steps and compare with the selection of ffd5c12."""
    limit = RuntimeConfig(CONFIG).models.models["mistral"].context_length
    fitting, overflowing = [], []
    for chars in range(560, 900, 4):
        pages = dense_pages(chars)
        finding, sent = checked(pages, full=True)
        doc = make_funnel_document().model_copy(update={"pages": pages})
        masked, _ = pseudonymize_identity_headers(doc)
        (original,) = evaluate_gate1([window_finding()], doc).findings
        with LocalContextIndex(masked) as index:
            excerpts, scope = _select_counter_excerpts(
                index, masked, original, max_bytes=min(12000, limit * 2)
            )
        before = {**sent[0], "untrusted_excerpts": excerpts, "search_scope": scope}
        before = json.loads(json.dumps(before))
        needed = _gate2b_input_tokens(before) + 512
        assert len(sent) == 1 and finding.finding_state == FindingState.GATE2_VERIFIED
        assert _gate2b_input_tokens(sent[0]) + 512 <= limit
        if needed <= limit:
            assert sent[0] == before
            fitting.append(needed)
        else:
            # Repaired, and not by dropping the context: most of the window stays in use.
            assert sum(map(len, sent[0]["untrusted_excerpts"].values())) > 2000
            overflowing.append(needed)
    # Both sides of the limit were really hit closely.
    assert limit - max(fitting) < 60 and min(overflowing) - limit < 60


def test_one_very_long_paragraph_is_checked_with_context():
    pages = dict(make_funnel_document().pages)
    pages[20] = "20 Abschnitt\n\nKreuzvalidierung Datensatz " + FILLER * 400
    finding, (excerpts,) = checked(pages)
    assert finding.finding_state == FindingState.GATE2_VERIFIED
    assert sum(map(len, excerpts.values())) > 2000
