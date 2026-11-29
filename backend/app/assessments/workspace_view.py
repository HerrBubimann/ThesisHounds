"""Released reviewer workspace projection, independent of workflow mutation."""

from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy

from app.assessments.comparison import balanced_findings, finding_groups, reviewer_questions
from app.assessments.record import Assessment
from app.assessments.reviewer_activity import time_summary
from app.assessments.routine_checks import numerical_consistency
from app.assessments.scientific_consistency import applied_method_candidates, reproducibility_report


def build_workspace(record: Assessment) -> dict:
    numerical = (
        deepcopy(record.review_bundle["results"]["numerical"]) if record.review_bundle else None
    )
    if numerical is None:
        numerical = numerical_consistency(record.document)
    methods = applied_method_candidates(record.document, record.profile, record.ai)
    confirmed = {(m["criterion_id"], m["family"]): m for m in record.method_confirmations}
    methods = [m for m in methods if (m["criterion_id"], m["family"]) not in confirmed]
    methods.extend(
        {
            "family": m["family"],
            "criterion_id": m["criterion_id"],
            "evidence": m["evidence"],
            "use": "APPLIED",
            "origin": "HUMAN_CONFIRMED",
        }
        for m in confirmed.values()
    )
    reproduction = reproducibility_report(record.document, record.profile, methods)
    decided = {d["criterion_id"] for d in record.decisions}
    # One request-local index, including supplements. Counts retain feedback history entries.
    criteria_by_finding = defaultdict(set)
    for primary in record.ai:
        for finding in [primary, *primary.supplemental]:
            criteria_by_finding[finding.finding_id].add(finding.criterion_id)
    feedback_counts = Counter(
        criterion
        for entry in record.finding_feedback
        for criterion in criteria_by_finding.get(entry["finding_id"], ())
    )
    return {
        "classification": record.classification,
        "analysis_id": record.id,
        "document_id": record.document.document_id,
        "finding_groups": finding_groups(record.document, record.ai),
        "balanced_review": balanced_findings(record.ai),
        "reproducibility": reproduction,
        "numerical": numerical,
        "questions": reviewer_questions(
            record.document, record.profile, record.ai, reproduction, numerical
        ),
        "notes": deepcopy(list({n["id"]: n for n in record.reviewer_notes}.values())),
        "method_confirmations": deepcopy(record.method_confirmations),
        "progress": {
            c.id: {
                "human_first_review_completed": bool(record.human),
                "decided": c.id in decided,
                "feedback_count": feedback_counts[c.id],
            }
            for c in record.profile.criteria
        },
        "review_time": time_summary(record),
        "automatic_grade_effect": False,
    }
