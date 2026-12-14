"""Scientific finding quality gate.

The gate validates technically. Passing it is no guarantee that a finding is true, and
it never approves anything: adoption into the report stays a human decision. Only
deterministic failures of criterion, document binding or original quotation block a
finding; everything else is flagged for the human reviewer.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from app.assessments.error_taxonomy import deterministic_error_candidates
from app.validation.evidence_validator import check_evidence
from app.validation.numeric_checks import check_percentage_statements

GateStatus = Literal["BLOCKED", "HUMAN_ATTENTION", "TECHNICAL_CHECKS_PASSED"]
CLEAN_SECURITY = {"NO_INDICATOR_FOUND", "HUMAN_REVIEWED"}
GATE_VERSION = "scientific-quality-gate.v1"


def document_hash(document) -> str:
    return (
        document.source_sha256
        or document.digest
        or hashlib.sha256(
            json.dumps(document.pages, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    )


def _step(number, name, status, detail, *, hard=False):
    return {
        "step": number,
        "name": name,
        "status": status,
        "detail": detail,
        "blocking": hard and status == "FAIL",
    }


def evaluate_gate(
    finding,
    document,
    *,
    criterion_ids,
    security_report=None,
    nli=None,
    counter_evidence=None,
) -> dict:
    steps = []
    # 1 criterion
    known = finding.criterion_id in set(criterion_ids)
    steps.append(
        _step(
            1,
            "CRITERION",
            "PASS" if known else "FAIL",
            "Kriterium im gewählten Profil." if known else "Kriterium nicht im Profil.",
            hard=True,
        )
    )
    # 2 document version
    current = document_hash(document)
    if not finding.document_hash:
        steps.append(_step(2, "DOCUMENT_VERSION", "WARN", "Befund nicht an Dokumenthash gebunden."))
    elif finding.document_hash != current:
        steps.append(
            _step(2, "DOCUMENT_VERSION", "FAIL", "Dokument seit Befund verändert.", hard=True)
        )
    else:
        steps.append(_step(2, "DOCUMENT_VERSION", "PASS", "Dokumenthash stimmt überein."))
    # 3 deterministic original quotation (recomputed, stored status is not trusted)
    recheck = check_evidence(
        document,
        finding.page,
        finding.quote,
        claim_type=finding.claim_type,
        required_context=finding.required_context,
    )
    if finding.claim_type == "ABSENCE":
        steps.append(
            _step(
                3,
                "ORIGINAL_QUOTE",
                "WARN",
                "Abwesenheitsbehauptung: kein Zitat prüfbar; " + recheck.detail,
            )
        )
    elif recheck.status == "QUOTE_MATCHED":
        steps.append(_step(3, "ORIGINAL_QUOTE", "PASS", recheck.detail))
    else:
        steps.append(_step(3, "ORIGINAL_QUOTE", "FAIL", recheck.detail, hard=True))
    # 4 semantic support (NLI is additional evidence only)
    if nli is None or nli.get("status") != "CLASSIFIED":
        steps.append(
            _step(4, "SEMANTIC_SUPPORT", "NOT_RUN", "Kein lokales NLI-Ergebnis verfügbar.")
        )
    elif nli.get("label") == "ENTAILMENT" and not nli.get("deterministic_flags"):
        steps.append(_step(4, "SEMANTIC_SUPPORT", "PASS", "NLI: Stütze; kein Wahrheitsbeweis."))
    else:
        steps.append(
            _step(
                4,
                "SEMANTIC_SUPPORT",
                "WARN",
                f"NLI: {nli.get('label')}; Flags: {','.join(nli.get('deterministic_flags', []))}",
            )
        )
    # 5 counter-evidence
    valid_counter = [
        p for p in finding.contradicting_evidence if p.get("status") == "QUOTE_MATCHED"
    ]
    if valid_counter:
        steps.append(_step(5, "COUNTER_EVIDENCE", "WARN", "Verifizierter Gegenbeleg vorhanden."))
    elif counter_evidence is None:
        steps.append(_step(5, "COUNTER_EVIDENCE", "NOT_RUN", "Gegenbelegsuche nicht ausgeführt."))
    elif counter_evidence.get("candidates"):
        steps.append(
            _step(
                5, "COUNTER_EVIDENCE", "WARN", "Mögliche Gegenbelege (unverifizierte Kandidaten)."
            )
        )
    else:
        steps.append(
            _step(
                5,
                "COUNTER_EVIDENCE",
                "PASS",
                "Keine Kandidaten im dokumentierten Suchumfang; kein Beweis der Abwesenheit.",
            )
        )
    # 6 scientific conclusion: only structural concerns are machine-checkable
    concerns = [c for c in finding.claim_checks if c.get("concern") not in (None, "NONE")]
    numeric = (
        check_percentage_statements({finding.page: document.pages.get(finding.page, "")})
        if finding.page
        else []
    )
    if finding.claim_type == "ABSENCE":
        steps.append(
            _step(
                6,
                "SCIENTIFIC_CONCLUSION",
                "WARN",
                "Fehlende Evidenz ist kein nachgewiesener wissenschaftlicher Fehler.",
            )
        )
    elif concerns or numeric:
        steps.append(
            _step(
                6,
                "SCIENTIFIC_CONCLUSION",
                "WARN",
                "Markierte Claim-Bedenken."
                if concerns
                else "Numerische Inkonsistenz-Kandidaten auf der zitierten Seite.",
            )
        )
    else:
        steps.append(
            _step(6, "SCIENTIFIC_CONCLUSION", "NOT_RUN", "Fachliche Schlussfolgerung: Mensch.")
        )
    # 7 methodology
    steps.append(
        _step(7, "METHODOLOGY", "NOT_RUN", "Methodische Einordnung nur durch menschliche Prüfung.")
    )
    # 8 security context
    state = security_report.state if security_report else "NOT_SCANNED"
    on_page = bool(
        security_report
        and finding.page
        and any(s.page == finding.page for s in security_report.findings)
    )
    if state in CLEAN_SECURITY and not on_page:
        steps.append(_step(8, "SECURITY_CONTEXT", "PASS", f"Sicherheitsstatus {state}."))
    else:
        steps.append(
            _step(
                8,
                "SECURITY_CONTEXT",
                "WARN",
                f"Sicherheitsstatus {state}; Befund möglicherweise von auffälligem Kontext "
                "beeinflusst." + (" Auffälligkeit auf zitierter Seite." if on_page else ""),
            )
        )
    # 9 independent counter-check
    status = finding.verification_status
    if status == "MODEL_SUPPORTED" and not finding.conflict:
        steps.append(
            _step(9, "INDEPENDENT_CHECK", "PASS", "Modellkonsens ist kein Wahrheitsbeweis.")
        )
    elif status in {"CHALLENGED", "UNRESOLVED"} or finding.conflict:
        steps.append(_step(9, "INDEPENDENT_CHECK", "WARN", f"Gegenprüfung: {status}."))
    else:
        steps.append(_step(9, "INDEPENDENT_CHECK", "NOT_RUN", f"Gegenprüfung: {status}."))
    # 10 human review marker
    steps.append(_step(10, "HUMAN_REVIEW", "WARN", "Menschliche Begutachtung erforderlich."))

    blocking = [s["name"] for s in steps if s["blocking"]]
    # Steps 6 and 7 are human-only by design; NOT_RUN there is not an automated gap.
    flagged = [
        s["name"]
        for s in steps
        if s["step"] < 10
        and s["status"] != "PASS"
        and not (s["step"] in {6, 7} and s["status"] == "NOT_RUN")
    ]
    overall: GateStatus = (
        "BLOCKED" if blocking else "HUMAN_ATTENTION" if flagged else "TECHNICAL_CHECKS_PASSED"
    )
    return {
        "version": GATE_VERSION,
        "status": overall,
        "steps": steps,
        "blocking_steps": blocking,
        "attention_steps": flagged,
        "security_status": state,
        "scientific_truth_verified": False,
        "human_review_status": "PENDING",
        "disclaimer": "TECHNICAL_VALIDATION_IS_NOT_SCIENTIFIC_TRUTH",
    }


def gate_findings(results, document, profile, security_report, nli_backend=None) -> None:
    """Run counter-evidence search, optional NLI and the gate for every (supplemental) finding."""
    from app.assessments.counter_evidence import find_counter_evidence
    from app.llm.errors import LLMError
    from app.services.context_management import LocalContextIndex
    from app.validation.nli import check_entailment

    criterion_ids = {c.id for c in profile.criteria}
    try:
        index = LocalContextIndex(document)
    except (LLMError, ValueError):
        index = None  # Scope is reported as not searched; the gate shows NOT_RUN.
    try:
        for primary in results:
            for finding in [primary, *primary.supplemental]:
                counter = None
                if index is not None:
                    counter = find_counter_evidence(index, finding, document).model_dump()
                nli = None
                if nli_backend is not None and finding.claim_type == "TEXT" and finding.quote:
                    nli = check_entailment(
                        nli_backend,
                        document.pages.get(finding.page or 0, ""),
                        finding.description,
                        page=finding.page,
                        premise_start=0,
                    ).model_dump()
                apply_quality_gate(
                    finding,
                    document,
                    criterion_ids=criterion_ids,
                    security_report=security_report,
                    nli=nli,
                    counter_evidence=counter,
                )
    finally:
        if index is not None:
            index.close()


def apply_quality_gate(
    finding, document, *, criterion_ids, security_report=None, nli=None, counter_evidence=None
):
    """Attach gate result, document binding and error candidates; never changes the quote."""
    if not finding.document_hash:
        finding.document_hash = document_hash(document)
    finding.security_status = security_report.state if security_report else "NOT_SCANNED"
    if nli is not None:
        finding.nli = nli
    if counter_evidence is not None:
        finding.counter_evidence = counter_evidence
    finding.quality_gate = evaluate_gate(
        finding,
        document,
        criterion_ids=criterion_ids,
        security_report=security_report,
        nli=finding.nli or None,
        counter_evidence=finding.counter_evidence or None,
    )
    candidates = deterministic_error_candidates(finding)
    if "ORIGINAL_QUOTE" in finding.quality_gate["blocking_steps"]:
        candidates.append("FABRICATED_EVIDENCE")  # candidate only: extraction may differ
    finding.error_candidates = list(dict.fromkeys([*finding.error_candidates, *candidates]))
    return finding.quality_gate
