"""Versioned deterministic relevance rule table for Gate 1 (A4-09).

Relevance is ALWAYS derived by Python rules from catalog/module/severity inputs and NEVER
trusted from the generating model. Status: draft proposal until team approval.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.assessments.contracts import Answer, ScientificRelevance
from app.assessments.finding_interfaces import S3RawFinding

# v3: relevance of layer-2 findings follows their content. Requested on 2026-12-22; the
# accountable subject confirmation is still open (S2-07, A4-09).
RELEVANCE_RULES_VERSION = "relevance-rules.v3"

BLOCK_NAMES: dict[int, str] = {
    1: "Problemstellung und Aufbau",
    2: "Fachliche Qualität und Methodik",
    3: "Literaturarbeit",
    4: "Form und Stil",
}

# Mapping for example/experiment criteria when no DHBW 1.1-4.5 criterion ID is used.
CRITERION_TO_BLOCK: dict[str, int] = {
    "structure": 1,
    "problem": 1,
    "content": 2,
    "methodology": 2,
    "argumentation": 2,
    "results": 2,
    "literature": 3,
    "sources": 3,
    "formal": 4,
    "style": 4,
}

# Canonical Layer-2 module defaults when no question_id and no method-profile severity apply.
S2_MODULE_RELEVANCE: dict[tuple[str, str], tuple[ScientificRelevance, str]] = {
    ("s2.staerken", "STRENGTH"): ("STRENGTH", "R2_S2_STRENGTH"),
    ("s2.claim_tracing", "QUESTION"): ("MEDIUM", "R8_S2_CLAIM_TRACING_QUESTION"),
    ("s2.sachliche_analyse", "CRITICISM"): ("HIGH", "R8_S2_SACHLICHE_ANALYSE_CRITICISM"),
    ("s2.roter_faden", "CRITICISM"): ("HIGH", "R8_S2_ROTER_FADEN_BREAK"),
    ("s2.roter_faden", "QUESTION"): ("MEDIUM", "R8_S2_ROTER_FADEN_QUESTION"),
    ("s2.zahlen_konsistenz", "CRITICISM"): ("HIGH", "R8_S2_ZAHLEN_KONSISTENZ_CONFLICT"),
    ("s2.methoden_advocatus", "CRITICISM"): ("HIGH", "R8_S2_METHODEN_ADVOCATUS_CRITICISM"),
    ("s2.methoden_advocatus", "QUESTION"): ("MEDIUM", "R8_S2_METHODEN_ADVOCATUS_QUESTION"),
    ("s2.literatur_pflicht", "CRITICISM"): ("MEDIUM", "R8_S2_LITERATUR_PFLICHT"),
    ("s2.literatur_pflicht", "QUESTION"): ("MEDIUM", "R8_S2_LITERATUR_PFLICHT"),
    ("s2.literatur_aktualitaet", "CRITICISM"): ("MEDIUM", "R8_S2_LITERATUR_AKTUALITAET"),
    ("s2.literatur_aktualitaet", "QUESTION"): ("MEDIUM", "R8_S2_LITERATUR_AKTUALITAET"),
    ("s2.literatur_gegenpositionen", "CRITICISM"): ("MEDIUM", "R8_S2_LITERATUR_GEGENPOSITIONEN"),
    ("s2.literatur_gegenpositionen", "QUESTION"): ("MEDIUM", "R8_S2_LITERATUR_GEGENPOSITIONEN"),
}

CLAIM_TRACING_RELEVANCE: dict[str, tuple[ScientificRelevance, str]] = {
    "widersprochen": ("HIGH", "R6_CT_CONTRADICTED"),
    "neu_im_fazit": ("HIGH", "R6_CT_NEW_IN_CONCLUSION"),
    "ungedeckt": ("HIGH", "R6_CT_UNSUPPORTED"),
    "ueberdehnt": ("MEDIUM", "R6_CT_OVEREXTENDED"),
    "nur_uebernommen": ("MEDIUM", "R6_CT_ADOPTED_ONLY"),
    "teilweise_gedeckt": ("MEDIUM", "R6_CT_PARTIALLY_SUPPORTED"),
    "gedeckt": ("LOW", "R6_CT_SUPPORTED"),
    "nicht_pruefbar": ("LOW", "R6_CT_NOT_VERIFIABLE"),
}

METHOD_SEVERITY_TO_RELEVANCE: dict[str, ScientificRelevance] = {
    "HIGH": "HIGH",
    "MEDIUM": "MEDIUM",
    "LOW": "LOW",
    "INFO": "LOW",
}


@dataclass(frozen=True)
class RelevanceDecision:
    relevance: ScientificRelevance
    rule_id: str
    rule_version: str = RELEVANCE_RULES_VERSION
    fallback_applied: bool = False
    note: str = ""


def infer_block_id(
    criterion_ids: list[str],
    question_id: str = "",
    explicit_block_id: int | None = None,
) -> int:
    """Deterministically map a finding onto one of the 4 DHBW blocks (1-4)."""
    if explicit_block_id in {1, 2, 3, 4}:
        return explicit_block_id
    for token in [question_id, *criterion_ids]:
        if not token:
            continue
        head = token.split(".", 1)[0].strip()
        if head in {"1", "2", "3", "4"}:
            return int(head)
        mapped = CRITERION_TO_BLOCK.get(token.casefold().strip())
        if mapped is not None:
            return mapped
    return 2


def assign_relevance(raw: S3RawFinding, *, extraction_ok: bool = True) -> RelevanceDecision:
    """Assign ``scientific_relevance`` purely by versioned rules (A4-09).

    Never reads model-proposed relevance. Precedence:
    1. Preset/style-only findings -> LOW (excluded from standard rule).
    2. Extraction loss / NOT_VERIFIABLE -> LOW (audit limit, never defect).
    3. Layer-1 catalog rules (R1-R6 aligned with catalog ``relevance-rules.v2``).
    4. Layer-2 Claim-Tracing / method-profile severity / canonical module table.
    5. Conservative explicit fallback -> MEDIUM (tagged ``R_FALLBACK``).
    """
    if raw.preset_only or raw.style_only or raw.module in {"s1.preset", "s1.palleduhn_stil"}:
        return RelevanceDecision(
            relevance="LOW",
            rule_id="R4_PRESET_OR_STYLE",
            note="Preset- oder reiner Stilhinweis: immer LOW, kein Einfluss auf Standardregel.",
        )

    if not extraction_ok or raw.s1_answer == Answer.NOT_VERIFIABLE:
        return RelevanceDecision(
            relevance="LOW",
            rule_id="R5_NOT_VERIFIABLE",
            note="Prüfgrenze / Extraktionsverlust: immer LOW, nie ein Mangel.",
        )

    # --- Layer 1 (catalog rules, aligned with P2 relevance-rules.v2) ---
    if raw.layer == "S1":
        is_core = (
            raw.is_core_question if raw.is_core_question is not None else ("-K" in raw.question_id)
        )
        is_exc = (
            raw.is_excellence_question
            if raw.is_excellence_question is not None
            else (
                "-E" in raw.question_id
                or (
                    raw.is_core_question is False
                    and bool(raw.question_id)
                    and "-M" not in raw.question_id
                )
            )
        )
        answer = raw.s1_answer
        if raw.is_ko_trigger or (is_core and answer == Answer.NOT_FULFILLED):
            return RelevanceDecision(
                relevance="HIGH",
                rule_id="R1_S1_CORE_DEFECT_OR_KO",
                note="Nicht erfüllte S1-Kernfrage oder K.o.-Auslöser -> HIGH.",
            )
        if is_exc and (answer == Answer.FULFILLED or raw.kind == "STRENGTH"):
            return RelevanceDecision(
                relevance="STRENGTH",
                rule_id="R2_S1_EXCELLENCE_STRENGTH",
                note="Erfüllte Exzellenzfrage -> Stärken-Kandidat (STRENGTH -> Gate 2a).",
            )
        if is_core and answer in {Answer.PARTIAL, Answer.CONTRADICTORY, Answer.UNCLEAR}:
            return RelevanceDecision(
                relevance="MEDIUM",
                rule_id="R2_S1_CORE_PARTIAL_OR_UNCLEAR",
                note="Kernfrage teilweise erfüllt, widersprüchlich oder unklar -> MEDIUM.",
            )
        if is_exc and answer in {
            Answer.NOT_FULFILLED,
            Answer.PARTIAL,
            Answer.CONTRADICTORY,
            Answer.UNCLEAR,
        }:
            return RelevanceDecision(
                relevance="MEDIUM",
                rule_id="R3_S1_EXCELLENCE_GAP",
                note="Exzellenzfrage nicht/teilweise erfüllt oder unklar -> MEDIUM.",
            )
        if answer in {Answer.FULFILLED, Answer.NOT_APPLICABLE}:
            return RelevanceDecision(
                relevance="LOW",
                rule_id="R6_S1_FULFILLED_OR_NA",
                note="Erfüllte Kernfrage oder nicht anwendbar -> LOW (keine Stärke).",
            )
        # S1 legacy finding without explicit 7-state answer (e.g. legacy AISecondReviewer).
        if raw.kind == "STRENGTH":
            return RelevanceDecision(
                relevance="STRENGTH",
                rule_id="R2_S1_LEGACY_STRENGTH",
                note="Stärken-Kandidat aus S1 -> STRENGTH (Gate 2).",
            )
        return RelevanceDecision(
            relevance="MEDIUM",
            rule_id="R_FALLBACK",
            fallback_applied=True,
            note="Keine spezifische S1-Regel gegriffen; konservativer Fallback MEDIUM.",
        )

    # --- Layer 2 (without question_id: Claim-Tracing, method severity, module table) ---
    if raw.kind == "STRENGTH":
        return RelevanceDecision(
            relevance="STRENGTH",
            rule_id="R2_S2_STRENGTH",
            note="Positiver Befund aus Schicht 2 -> STRENGTH (immer durch Gate 2).",
        )

    if raw.claim_tracing_status is not None:
        rel, rid = CLAIM_TRACING_RELEVANCE[raw.claim_tracing_status]
        if raw.claim_tracing_status == "ueberdehnt" and raw.centrality == "CENTRAL":
            # An overstated main result is a core defect and must reach the skeptic (Gate 2).
            rel, rid = "HIGH", "R6_CT_OVEREXTENDED_CENTRAL"
        return RelevanceDecision(
            relevance=rel,
            rule_id=rid,
            note=f"Claim-Tracing-Status '{raw.claim_tracing_status}' -> {rel}.",
        )

    if raw.severity is not None and raw.severity_source == "METHOD_PROFILE":
        rel = METHOD_SEVERITY_TO_RELEVANCE[raw.severity]
        return RelevanceDecision(
            relevance=rel,
            rule_id=f"R7_METHOD_PROFILE_SEVERITY_{raw.severity}",
            note=f"Relevanz aus Methodenprofil-Severity '{raw.severity}' -> {rel}.",
        )

    module_hit = S2_MODULE_RELEVANCE.get((raw.module, raw.kind))
    if module_hit is not None:
        rel, rid = module_hit
        if raw.module == "s2.sachliche_analyse" and raw.centrality == "LOCAL":
            # A detail away from the central argument is no core defect. Unknown stays HIGH, so
            # a missing research question never spares a finding the skeptic.
            rel, rid = "MEDIUM", "R8_S2_SACHLICHE_ANALYSE_LOCAL"
        return RelevanceDecision(
            relevance=rel,
            rule_id=rid,
            note=f"Modulregel für ({raw.module}, {raw.kind}) -> {rel}.",
        )

    if raw.kind in {"QUESTION", "OBSERVATION"}:
        return RelevanceDecision(
            relevance="MEDIUM",
            rule_id="R8_S2_OPEN_QUESTION_OR_OBSERVATION",
            note="Offene Frage oder Beobachtung aus Schicht 2 -> MEDIUM.",
        )

    return RelevanceDecision(
        relevance="MEDIUM",
        rule_id="R_FALLBACK",
        fallback_applied=True,
        note="Keine spezifische S2-Regel gegriffen; konservativer Fallback MEDIUM.",
    )
