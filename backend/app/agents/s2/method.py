"""Track 2 of layer 2: method fusion (existing Methodik-Planner motor + Methoden-Advocatus).

The planner (``agents/adaptive_assessment.plan_specialists``) already separates APPLIED methods
from mere mentions. The advocatus takes over its diagnosis and only approved method checks; it
writes a compact memo of method pitfalls and two to three alternative methods, always phrased as
open review questions. Draft method profiles are never activated here.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.agents.s2.common import S2Context
from app.assessments.finding_interfaces import S3RawFinding
from app.assessments.methods import excludes_application
from app.schemas.domain import StrictModel
from app.validation.evidence_validator import check_evidence_tolerant

METHODEN_ADVOCATUS = "s2.methoden_advocatus"
METHODIK_PLANNER = "s2.methodik_planner"
# A3-22: operationally only explicitly APPLIED methods trigger the Methoden-Advocatus.
APPLIED_STATES = frozenset({"APPLIED"})


class Pitfall(StrictModel):
    check_id: str = Field(default="", max_length=80)
    method_id: str = Field(min_length=1, max_length=40)
    question: str = Field(min_length=1, max_length=300)
    rationale: str = Field(min_length=1, max_length=500)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class Alternative(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=400)
    question: str = Field(min_length=1, max_length=300)


class MethodMemo(StrictModel):
    method_memo: list[Pitfall] = Field(default_factory=list, max_length=4)
    alternatives: list[Alternative] = Field(default_factory=list, max_length=3)


SYSTEM_ADVOCATUS = (
    "You are the methods devil's advocate for an academic thesis. You receive the planner's "
    "diagnosis of the methods actually applied (with quotes), optional approved method checks "
    "and passages of the method chapter. Write a compact memo: (a) up to four pitfalls inside "
    "the applied method, each anchored by a verbatim quote and phrased as an open question; "
    "(b) two to three reasoned alternative methods, phrased as open questions. Do not claim "
    "that the thesis is wrong. Supply check_id only when an approved check directly applies."
)


def planner_summary(plan: dict | None) -> dict:
    """Planner state for the run report (no new diagnosis; the motor stays the planner)."""
    if not plan:
        return {"status": "NOT_RUN", "reason": "PLANNER_NOT_EXECUTED_IN_THIS_RUN"}
    procedures = (plan.get("understanding") or {}).get("procedures") or []
    return {
        "status": plan.get("status", "UNKNOWN"),
        **({"reason": str(plan["reason"])[:120]} if plan.get("reason") else {}),
        "mode": plan.get("mode"),
        "procedures": [
            {"id": p.get("id"), "family": p.get("family"), "use": p.get("use")} for p in procedures
        ],
        "applied": sum(p.get("use") in APPLIED_STATES for p in procedures),
    }


def _locate(ctx: S2Context, quote: str, preferred_page: int | None = None) -> int | None:
    """Locate method evidence using Gate-1 tolerant matching (exact or PDF-normalized)."""
    if not quote or not quote.strip():
        return None
    if preferred_page is not None:
        if preferred_page not in ctx.document.pages:
            return None
        check = check_evidence_tolerant(ctx.document, preferred_page, quote)
        if check.status == "QUOTE_MATCHED" and check.pdf_page is not None:
            return check.pdf_page
        return None
    matches = []
    for page in sorted(ctx.document.pages):
        check = check_evidence_tolerant(ctx.document, page, quote)
        if check.status == "QUOTE_MATCHED" and check.pdf_page is not None:
            matches.append(page)
    return matches[0] if len(matches) == 1 else None


async def methoden_advocatus(
    ctx: S2Context,
    plan: dict | None,
    method_checks: list[dict],
    *,
    profile_statuses: dict[str, str] | None = None,
) -> tuple[list[S3RawFinding], dict]:
    if plan and plan.get("reason") == "POLICY_BLOCKED_CLASSIFICATION":
        return [], {"status": "NOT_RUN", "reason": "POLICY_BLOCKED_CLASSIFICATION"}
    if not plan or not str(plan.get("status", "")).startswith("VALIDATED"):
        return [], {"status": "NOT_RUN", "reason": "NO_VALIDATED_PLANNER_DIAGNOSIS"}
    procedures = [
        p
        for p in (plan.get("understanding") or {}).get("procedures") or []
        if p.get("use") in APPLIED_STATES
    ]
    ids = [p.get("id") for p in procedures]
    if any(not identifier for identifier in ids) or len(ids) != len(set(ids)):
        raise ValueError("INVALID_METHOD_IDS")
    statuses_map = profile_statuses or {}
    methods = []
    for procedure in procedures:
        evidence = []
        for ref in procedure.get("evidence") or []:
            page = _locate(ctx, ref.get("quote", ""), ref.get("page"))
            if (
                page is not None
                and ctx.verify(METHODEN_ADVOCATUS, page, ref["quote"]) is not None
                and not excludes_application(ctx.document.pages[page], ref["quote"])
            ):
                if (
                    ref.get("start") is not None
                    and ctx.document.pages[page][ref["start"] : ref.get("end")] != ref["quote"]
                ):
                    continue
                evidence.append(
                    {
                        **{k: ref[k] for k in ("span_id", "start", "end") if k in ref},
                        "page": page,
                        "quote": ref["quote"],
                    }
                )
        if evidence:
            family = str(procedure.get("family", "")).upper()
            raw_status = statuses_map.get(family)
            prof_status = (
                "APPROVED"
                if raw_status == "APPROVED"
                else "DRAFT_UNAPPROVED"
                if raw_status == "DRAFT"
                else "NO_PROFILE"
            )
            methods.append(
                {
                    "id": procedure.get("id"),
                    "name": procedure.get("name"),
                    "family": family,
                    "use": procedure.get("use"),
                    "profile_status": prof_status,
                    "evidence": evidence,
                }
            )
    if not methods:
        return [], {"status": "NOT_RUN", "reason": "NO_APPLIED_METHOD_WITH_LOCATED_EVIDENCE"}
    # An approved check supplies severity only for an explicit, unambiguous binding.
    approved = {m["family"] for m in methods if m["profile_status"] == "APPROVED"}
    method_checks = [entry for entry in method_checks if entry.get("profile") in approved]
    checks = {
        (entry["profile"], check["id"]): (check["severity"], entry.get("version", ""))
        for entry in method_checks
        for check in entry.get("checks", [])
    }
    skeleton = {"methods": methods, "approved_method_checks": method_checks, "pages": {}}
    budget = ctx.text_budget(SYSTEM_ADVOCATUS, skeleton, MethodMemo, ctx.max_output_tokens)
    excerpt = ctx.excerpt(("methodik",), budget)
    memo = await ctx.ask(
        METHODEN_ADVOCATUS,
        SYSTEM_ADVOCATUS,
        {**skeleton, "pages": excerpt.pages},
        MethodMemo,
        method_questions=True,
    )
    method_by_id = {m["id"]: m for m in methods}
    findings: list[S3RawFinding] = []
    pitfalls = []
    # Emit verified INFERRED USES edges for applied methods (A3-07).
    rq_spans = ctx.research_questions()
    for m in methods:
        ev = m["evidence"][0]
        if rq_spans:
            ctx.add_edge(
                METHODEN_ADVOCATUS,
                "USES",
                rq_spans[0].page,
                rq_spans[0].quote,
                ev["page"],
                ev["quote"],
                label=f"applied:{m['family']}",
            )
    for pitfall in memo.method_memo:
        if (
            pitfall.method_id not in method_by_id
            or not pitfall.question.strip().endswith("?")
            or pitfall.question.count("?") != 1
        ):
            continue
        if ctx.verify(METHODEN_ADVOCATUS, pitfall.page, pitfall.quote) is None:
            continue
        matched_method = method_by_id[pitfall.method_id]
        severity, version = checks.get((matched_method["family"], pitfall.check_id), (None, ""))
        if pitfall.check_id and severity is None:
            continue
        pitfalls.append(pitfall.model_dump())
        findings.append(
            ctx.finding(
                METHODEN_ADVOCATUS,
                "2.2",
                "QUESTION",
                f"Methodische Prüf-Frage ({pitfall.method_id}): {pitfall.question}",
                pitfall.rationale,
                pitfall.page,
                pitfall.quote,
                severity=severity,
                extra={
                    "memo_part": "pitfall",
                    "profile_version": version,
                    "check_id": pitfall.check_id,
                    "method_id": pitfall.method_id,
                    "method_family": matched_method["family"],
                    "profile_status": matched_method["profile_status"],
                },
            )
        )
    alternatives = []
    names = set()
    questions = set()
    for item in memo.alternatives:
        key = " ".join(item.name.casefold().split())
        question = " ".join(item.question.casefold().split())
        if (
            not key
            or key in names
            or question in questions
            or not question.endswith("?")
            or question.count("?") != 1
            or not item.reason.strip()
        ):
            continue
        names.add(key)
        questions.add(question)
        alternatives.append(item.model_dump())
    alternatives_status: Literal["COMPLETE", "INCOMPLETE"] = (
        "COMPLETE" if 2 <= len(alternatives) <= 3 else "INCOMPLETE"
    )
    if alternatives_status == "COMPLETE":
        anchor = methods[0]["evidence"][0]
        findings.append(
            ctx.finding(
                METHODEN_ADVOCATUS,
                "2.2",
                "QUESTION",
                "Alternative Methoden als offene Prüf-Fragen: "
                + " | ".join(f"{a['name']}: {a['question']}" for a in alternatives),
                " ".join(f"{a['name']}: {a['reason']}" for a in alternatives),
                anchor["page"],
                anchor["quote"],
                extra={"memo_part": "alternatives", "count": len(alternatives)},
            )
        )
    unapproved = [m["family"] for m in methods if m["profile_status"] != "APPROVED"]
    return findings, {
        "status": "COMPLETED"
        if alternatives_status == "COMPLETE" and len(pitfalls) == len(memo.method_memo)
        else "PARTIAL",
        "reason": ""
        if alternatives_status == "COMPLETE" and len(pitfalls) == len(memo.method_memo)
        else "INCOMPLETE_METHOD_MEMO",
        "coverage": excerpt.coverage(),
        "artifact": {
            "memo_format": "open_review_questions",
            "methods": [
                {k: m[k] for k in ("id", "name", "family", "use", "profile_status", "evidence")}
                for m in methods
            ],
            "mixed_methods_detected": len({m["family"] for m in methods}) > 1,
            "approved_method_checks": len(method_checks),
            "unapproved_or_missing_profiles": unapproved,
            "pitfalls": pitfalls,
            "alternatives": alternatives,
            "alternatives_status": alternatives_status,
        },
    }
