"""Reusable synthetic S1/S2 fixtures and scripted Gate 2/3/Texter providers (AP 0 & AP 6).

Strictly synthetic text only; never contains real theses, personal data or Palleduhn originals.
"""

from __future__ import annotations

import json
from typing import Any

from app.assessments.contracts import Answer
from app.assessments.finding_interfaces import ClaimTracingEntry, S3RawFinding
from app.llm.providers.base import Completion
from app.models.schemas import LocalModel
from app.services.document_store import Document

SYNTHETIC_FUNNEL_PAGES: dict[int, str] = {
    1: (
        "Studierender: Max Mustermann\n"
        "Unternehmen: Synthetik GmbH\n"
        "1 Einleitung\n"
        "Forschungsfrage: Wie verbessert ein mehrstufiger Qualitätsfilter die Nachvollziehbarkeit "
        "wissenschaftlicher Gutachten? Zielsetzung ist die systematische Trennung von Relevanz "
        "und Belegsicherheit."
    ),
    2: (
        "2 Theoretische Grundlagen\n"
        "Die Eval-\n"
        "uierung nutzt eine ef\ufb01ziente „kontextbezogene Analyse“ auf Basis expliziter "
        "Belegstellen. Frühere Arbeiten betonen Transparenz als Kerngütekriterium."
    ),
    3: (
        "3 Methodik\n"
        "In der Erhebung stimmten 30 von 40 Teilnehmenden (75,0 %) der Strukturierung zu. "
        "Die Anteile der Gruppen betragen 40 %, 35 % und 25 % (Summe 100 %). "
        "Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %. "
        "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
        "ohne Kreuzvalidierung."
    ),
    4: (
        "4 Ergebnisse\n"
        "Das vorgeschlagene Verfahren erreichte eine Genauigkeit von 91,5 % "
        "gegenüber der Baseline. "
        "Die Ergebnisse zeigen eine konsistente Verbesserung in allen vier untersuchten Blöcken. "
        "Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen abgeleitet."
    ),
    5: (
        "5 Limitationen und Diskussion\n"
        "Einschränkung: Die Ergebnisse gelten ausschließlich für die untersuchte synthetische "
        "Stichprobe im Jahr 2024; eine Generalisierung auf andere Branchen wird ausdrücklich "
        "ausgeschlossen. Die Kontrollgruppe sowie die detaillierte Stichprobenbeschreibung "
        "werden im Anhang vollständig dokumentiert."
    ),
    6: (
        "6 Fazit und Literaturverzeichnis\n"
        "Das Fazit beantwortet die Forschungsfrage und formuliert offene Forschungsfragen.\n"
        "Literaturverzeichnis\n"
        "[MUE2024] Müller (2024): Synthetische Bewertungsverfahren. DOI: 10.1000/synthetic-2024."
    ),
}

SYNTHETIC_PAGE_MAP: dict[int, str] = {
    1: "Titel",
    2: "I",
    3: "1",
    4: "2",
    5: "3",
    6: "4",
}


def make_funnel_document(case_id: str = "case-funnel", *, complete: bool = True) -> Document:
    return Document(
        document_id="synthetic-funnel-doc",
        analysis_id=case_id,
        classification="PUBLIC",
        pages=dict(SYNTHETIC_FUNNEL_PAGES),
        complete=complete,
        source_sha256="a" * 64,
    )


def make_s1_finding(
    finding_id: str = "s1-f1",
    *,
    case_id: str = "case-funnel",
    criterion_id: str = "2.2",
    question_id: str = "2.2-K1",
    is_core: bool = True,
    is_exc: bool = False,
    answer: Answer = Answer.NOT_FULFILLED,
    method: str = "KI",
    kind: str = "CRITICISM",
    description: str = "Keine Kreuzvalidierung dokumentiert",
    page: int | None = 3,
    printed_page: str | None = None,
    quote: str = (
        "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz ohne Kreuzvalidierung."
    ),
    claim_type: str = "TEXT",
    search_scope: list[str] | None = None,
    absence_reason: str = "",
    preset_only: bool = False,
    style_only: bool = False,
    is_ko_trigger: bool = False,
    manufacturer: str = "Alibaba",
    model_id: str = "qwen",
    **extra: Any,
) -> S3RawFinding:
    return S3RawFinding(
        finding_id=finding_id,
        case_id=case_id,
        layer="S1",
        module="s1.preset"
        if preset_only
        else ("s1.palleduhn_stil" if style_only else f"s1.{method.lower().replace('+', '_')}"),
        criterion_ids=[criterion_id],
        kind=kind,  # type: ignore[arg-type]
        description=description,
        rationale="GENERATOR_PRIVATE_RATIONALE_MUST_NOT_LEAK_TO_GATE2",
        page=page,
        printed_page=printed_page,
        quote=quote,
        claim_type=claim_type,  # type: ignore[arg-type]
        question_id=question_id,
        is_core_question=is_core,
        is_excellence_question=is_exc,
        is_ko_trigger=is_ko_trigger,
        s1_answer=answer,
        s1_method=method,  # type: ignore[arg-type]
        search_scope=search_scope or [],
        absence_reason=absence_reason,
        preset_only=preset_only,
        style_only=style_only,
        model_id=model_id,
        manufacturer=manufacturer,
        model_digest="MOCK",
        prompt_version="s1-question.v1",
        rule_version="s1-rule.v1",
        **extra,
    )


def make_s2_finding(
    finding_id: str = "s2-f1",
    *,
    case_id: str = "case-funnel",
    module: str = "s2.sachliche_analyse",
    criterion_ids: list[str] | None = None,
    kind: str = "CRITICISM",
    description: str = "Fehlende Kreuzvalidierung gefährdet die Aussagekraft der Modellgüte",
    page: int | None = 3,
    printed_page: str | None = None,
    quote: str = (
        "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz ohne Kreuzvalidierung."
    ),
    severity: str | None = None,
    claim_tracing_status: str | None = None,
    manufacturer: str = "Alibaba",
    model_id: str = "qwen",
    **extra: Any,
) -> S3RawFinding:
    return S3RawFinding(
        finding_id=finding_id,
        case_id=case_id,
        layer="S2",
        module=module,
        criterion_ids=criterion_ids or ["2.2"],
        kind=kind,  # type: ignore[arg-type]
        description=description,
        rationale="GENERATOR_PRIVATE_RATIONALE_MUST_NOT_LEAK_TO_GATE2",
        page=page,
        printed_page=printed_page,
        quote=quote,
        severity=severity,  # type: ignore[arg-type]
        claim_tracing_status=claim_tracing_status,  # type: ignore[arg-type]
        model_id=model_id,
        manufacturer=manufacturer,
        model_digest="MOCK",
        prompt_version="s2-agent.v1",
        **extra,
    )


def make_claim_tracing_entries() -> list[ClaimTracingEntry]:
    return [
        ClaimTracingEntry(
            claim_id="CT-01",
            statement="Breite Übertragbarkeit auf sämtliche Branchen wird im Fazit abgeleitet.",
            claim_type="Verallgemeinerung",
            expression_strength="stark",
            status="ueberdehnt",
            page=4,
            printed_page="2",
            quote=(
                "Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen "
                "abgeleitet."
            ),
            limitations_checked=True,
            finding_id="s2-ct-01",
        ),
        ClaimTracingEntry(
            claim_id="CT-02",
            statement="Das Verfahren verbessert die Genauigkeit auf 91,5 % gegenüber der Baseline.",
            claim_type="Ergebnis",
            expression_strength="mittel",
            status="gedeckt",
            page=4,
            printed_page="2",
            quote=(
                "Das vorgeschlagene Verfahren erreichte eine Genauigkeit von 91,5 % "
                "gegenüber der Baseline."
            ),
            limitations_checked=False,
        ),
    ]


class ScriptedP4Provider:
    """Deterministic mock LLMProvider for Gate 2, Gate 3 Panel and Prose Drafter tests."""

    def __init__(
        self,
        *,
        g2a_by_claim: dict[str, dict] | None = None,
        g2b_by_claim: dict[str, dict] | None = None,
        prose_output: dict | None = None,
        panel_with_vote_tally: bool = False,
        fail_models: set[str] | None = None,
    ) -> None:
        self.g2a_by_claim = g2a_by_claim or {}
        self.g2b_by_claim = g2b_by_claim or {}
        self.prose_output = prose_output
        self.panel_with_vote_tally = panel_with_vote_tally
        self.fail_models = fail_models or set()
        self.calls: list[dict] = []

    async def discover(self):
        return [
            LocalModel(name=name, size=1, digest="MOCK")
            for name in ("qwen3:8b", "mistral:7b", "llama3.1:8b")
        ]

    async def resources(self):
        return {"loaded_models": []}

    async def health(self):
        return True

    async def capabilities(self, name):
        return {"capabilities": ["completion"], "mocked": True}

    async def complete(self, model, messages, output_schema, max_tokens, *, unload):
        from app.llm.errors import LLMError

        self.calls.append(
            {"model": model.id, "manufacturer": model.manufacturer, "messages": messages}
        )
        if model.id in self.fail_models or model.name in self.fail_models:
            raise LLMError(503, "MOCK_MODEL_UNAVAILABLE")

        props = output_schema["properties"] if output_schema else {}
        payload = json.loads(messages[-1]["content"])

        if "quote_supports_claim" in props:
            claim = payload.get("claim", "")
            data = {
                "quote_supports_claim": "SUPPORTED",
                "rationale": "Zitat stützt die Behauptung im angegebenen Kontext.",
                "context_gap": "",
            }
            for key, override in self.g2a_by_claim.items():
                if key in claim:
                    data = {**data, **override}
                    break
        elif "counter_found" in props:
            claim = payload.get("claim", "")
            data = {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "Kein widerlegender Gegenbeleg im untersuchten Suchumfang gefunden.",
                "counter_page": None,
                "counter_quote": "",
                "addresses_s1_requirement": False,
            }
            for key, override in self.g2b_by_claim.items():
                if key in claim:
                    data = {**data, **override}
                    break
        elif "argument" in props:
            persp = payload.get("perspective", "methodik")
            if self.panel_with_vote_tally:
                arg = f"Perspektive {persp}: 3/3 und 2 von 3 Stimmen sehen Handlungsbedarf."
            else:
                arg = f"Perspektive {persp}: Sachliche Einordnung des methodischen Risikos."
            data = {
                "argument": arg,
                "caveat": f"Einschränkung aus Sicht {persp}: Kontext im Anhang beachten.",
                "cited_page": 3,
                "cited_quote": (
                    "Als Baseline diente eine logistische Regression mit einer "
                    "Genauigkeit von 88,5 %."
                ),
            }
        elif "consensus_text" in props:
            if self.panel_with_vote_tally:
                data = {
                    "consensus_text": "Alle Perspektiven (3/3) betonen Transparenz.",
                    "dissent_text": "2 von 3 Perspektiven betonen den Praxisbezug.",
                    "open_questions": ["Wie wurde die Stichprobe abgegrenzt?"],
                }
            else:
                data = {
                    "consensus_text": (
                        "Übereinstimmend wird die fehlende Kreuzvalidierung hervorgehoben."
                    ),
                    "dissent_text": (
                        "Unterschiedliche Gewichtung zwischen Praxisrelevanz und Methodik."
                    ),
                    "open_questions": ["Welche alternativen Validierungsverfahren wurden erwogen?"],
                }
        elif "sections" in props:
            if self.prose_output is not None:
                data = self.prose_output
            else:
                adopted = payload.get("adopted_items", [])
                by_block: dict[str, list[dict]] = {
                    "block_1": [],
                    "block_2": [],
                    "block_3": [],
                    "block_4": [],
                    "summary": [],
                }
                for item in adopted:
                    sec = f"block_{item['block_id']}"
                    cites = [
                        {"page": c["pdf_page"], "quote": c["quote"]}
                        for c in item.get("citations", [])
                        if c.get("pdf_page") and c.get("quote")
                    ]
                    by_block[sec].append(
                        {
                            "text": (
                                f"Zur Bewertung von {item['criterion_id']}: "
                                f"{item['statement'].rstrip('.')}."
                            ),
                            "finding_ids": [item["finding_id"]],
                            "citations": cites,
                        }
                    )
                if adopted:
                    by_block["summary"].append(
                        {
                            "text": (
                                "Zusammenfassend stützt sich der Entwurf ausschließlich auf "
                                "die übernommenen Befunde."
                            ),
                            "finding_ids": [item["finding_id"] for item in adopted[:5]],
                            "citations": [],
                        }
                    )
                data = {
                    "sections": [
                        {"section_id": sid, "sentences": sents} for sid, sents in by_block.items()
                    ]
                }
        else:
            data = {"verdict": "UNCERTAIN", "rationale": "MOCK fallback"}

        return Completion(
            text=json.dumps(data, ensure_ascii=False),
            model=model.name,
            input_tokens=50,
            output_tokens=40,
        )
