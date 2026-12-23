"""Five logical stages over existing findings; synthesis cannot invent new claims."""

from collections import defaultdict

from app.assessments.contracts import (
    FindingRelation,
    UnifiedFinding,
    VerificationEvent,
    VersionManifest,
)
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError
from app.schemas.domain import now


def scientific_review(document, profile, graph, findings, *, method_version, reference_version):
    graph.require_document(document)
    catalog = {c.id for c in profile.criteria}
    spans = {s.id: s for s in graph.spans}
    values, events = [], []
    originals = [f for primary in findings for f in [primary, *primary.supplemental]]
    if len({f.finding_id for f in originals}) != len(originals):
        raise LLMError(422, "DUPLICATE_FINDING_ID")
    for original in originals:
        if original.assessment_id != graph.case_id or original.criterion_id not in catalog:
            raise LLMError(422, "SCIENTIFIC_FINDING_SCOPE_DENIED")
        primary = graph.anchor(original.page, original.quote)
        supporting, counter = ([primary] if primary else []), []
        invalid_support = False
        for p in original.supporting_passages:
            anchor = graph.anchor(p.page, p.quote)
            if anchor:
                supporting.append(anchor)
            else:
                invalid_support = True
        for claim in original.scientific_claims:
            for passage in claim.counterevidence:
                anchor = graph.anchor(passage.page, passage.quote)
                if anchor:
                    counter.append(anchor)
        for round_ in original.verification_rounds:
            anchor = graph.anchor(round_.get("counter_page"), round_.get("counter_quote", ""))
            if anchor:
                counter.append(anchor)
        item = UnifiedFinding(
            finding_id=original.finding_id,
            case_id=document.analysis_id,
            criterion_ids=[original.criterion_id],
            layer="S1",
            module=original.agent_id,
            kind="STRENGTH"
            if original.kind == "STRENGTH"
            else "QUESTION"
            if original.kind in {"OPEN_QUESTION", "UNVERIFIABLE"}
            else "CRITICISM"
            if original.kind in {"WEAKNESS", "METHOD_CONCERN", "SOURCE_ISSUE", "FORMAL_ISSUE"}
            else "OBSERVATION",
            description=original.description,
            rationale=original.rationale,
            potential_impact="Scope and scientific effect require independent human review",
            relevance="MEDIUM",
            evidence_certainty="LOW",
            certainty_reason="Exact text and model agreement do not verify scientific truth",
            uncertainties=list(
                dict.fromkeys([*original.unverifiable_aspects, "NOT_EXPERT_VERIFIED"])
            ),
            evidence_ids=list(dict.fromkeys(supporting)),
            counter_evidence_ids=list(dict.fromkeys(counter)),
            provenance=[
                {
                    **original.provenance,
                    "module": original.agent_id,
                    "legacy_origin": original.origin,
                }
            ],
            versions=VersionManifest(
                document=graph.document_hash,
                catalog=content_digest(profile.model_dump()),
                graph=graph.id,
                extractor=graph.extractor_version,
                model=original.model_digest or "legacy:unknown",
                prompt=original.provenance.get("prompt_version", "legacy:unknown"),
                rules="verification.v1",
                method_profiles=method_version,
                reference_library=reference_version,
            ),
            colloquium_question=(original.open_questions or [""])[0],
        )

        def event(stage, outcome, reason, item=item):
            events.append(
                VerificationEvent(
                    finding_id=item.finding_id,
                    finding_version=item.version,
                    stage=stage,
                    outcome=outcome,
                    reason=reason,
                    verifier_version="scientific-verification.v1",
                    input_hash=content_digest(item.model_dump()),
                    timestamp=now().isoformat(),
                )
            )

        if not graph.quality_report["complete"] or any(
            spans[s].quality != "TEXT_EXACT" for s in item.evidence_ids
        ):
            item.verification_status = "NOT_VERIFIABLE"
            event("V1", "NOT_VERIFIABLE", "Extraction incomplete or visual object unverified")
        elif original.claim_type == "ABSENCE":
            item.verification_status = "UNRESOLVED"
            event("V1", "UNRESOLVED", "Search coverage cannot prove semantic absence")
        elif not primary or invalid_support:
            item.verification_status = "INVALID"
            event("V1", "INVALID", "Missing, ambiguous or incorrect exact original anchor")
        else:
            event("V1", "SUPPORTED", "Exact original text only; interpretation unverified")
        # Existing counter-review assesses meaning and actively seeks alternatives.
        # Record its two responsibilities separately; never fabricate a second model call.
        rounds = [r for r in original.verification_rounds if "verdict" in r]
        challenged = any(r["verdict"] == "UNSUPPORTED" for r in rounds)
        uncertain = any(r["verdict"] == "UNCERTAIN" or r.get("missing_context") for r in rounds)
        outcome = "CHALLENGED" if challenged else "UNRESOLVED"
        if item.verification_status in {"INVALID", "NOT_VERIFIABLE"}:
            event("V2", "SKIPPED", "V1 did not establish usable evidence")
            event("V3", "SKIPPED", "V1 did not establish usable evidence")
        else:
            item.verification_status = outcome
            event(
                "V2",
                outcome,
                "Existing counter-review interpretation; human validation required"
                if rounds
                else "No separate semantic verification available",
            )
            event(
                "V3",
                "CHALLENGED" if challenged or uncertain else "UNRESOLVED",
                "Bounded existing adversarial review; agreement is not a truth proof"
                if rounds
                else "Not requested or no independent verifier available",
            )
        values.append(item)

    # Exact duplicate causes only. Similarity is not proof of a shared cause.
    groups = defaultdict(list)
    for item in values:
        groups[
            (
                tuple(item.criterion_ids),
                item.kind,
                item.verification_status,
                " ".join(item.description.casefold().split()),
                tuple(item.evidence_ids),
            )
        ].append(item)
    representatives = []
    for group in groups.values():
        first = group[0]
        representatives.append(first.finding_id)
        for duplicate in group[1:]:
            first.provenance.extend(duplicate.provenance)
            first.counter_evidence_ids = list(
                dict.fromkeys([*first.counter_evidence_ids, *duplicate.counter_evidence_ids])
            )
            duplicate.related_findings.append(
                FindingRelation(finding_id=first.finding_id, version=1, type="DUPLICATES")
            )
    for i, first in enumerate(values):
        for second in values[i + 1 :]:
            if set(first.evidence_ids) & set(second.evidence_ids) and (first.kind, second.kind) in {
                ("STRENGTH", "CRITICISM"),
                ("CRITICISM", "STRENGTH"),
            }:
                for a, b in ((first, second), (second, first)):
                    a.related_findings.append(
                        FindingRelation(
                            finding_id=b.finding_id, version=b.version, type="CONTRADICTS"
                        )
                    )
                    if a.verification_status not in {"INVALID", "NOT_VERIFIABLE"}:
                        a.verification_status = "UNRESOLVED"
                    a.uncertainties.append("POSSIBLE_CROSS_FINDING_CONFLICT")
    for item in values:
        # Revalidate dictionaries appended above and preserve every provenance in the audit.
        item = UnifiedFinding.model_validate(item.model_dump())
        for stage, reason in (
            ("V4", "Exact duplicates grouped; conflict candidates preserved"),
            ("V5", "Extractive synthesis; no new factual assertions or grades"),
        ):
            events.append(
                VerificationEvent(
                    finding_id=item.finding_id,
                    finding_version=item.version,
                    stage=stage,
                    outcome="RECORDED",
                    reason=reason,
                    verifier_version="scientific-verification.v1",
                    input_hash=content_digest(item.model_dump()),
                    timestamp=now().isoformat(),
                )
            )
    visible = [
        v for v in values if v.verification_status != "INVALID" and v.finding_id in representatives
    ]
    return {
        "schema_version": "scientific-review.v1",
        "case_id": document.analysis_id,
        "graph_id": graph.id,
        "findings": [v.model_dump() for v in visible],
        "verification_events": [e.model_dump() for e in events],
        "invalid_finding_ids": [v.finding_id for v in values if v.verification_status == "INVALID"],
        "groups": [[v.finding_id for v in group] for group in groups.values()],
        "synthesis": [
            {
                "finding_id": v.finding_id,
                "presentation": "OPEN_QUESTION"
                if v.verification_status != "SUPPORTED" or v.evidence_certainty == "LOW"
                else v.kind,
                "question": v.colloquium_question,
            }
            for v in visible
        ],
        "semantic_truth_verified": False,
        "automatic_grade_effect": False,
    }
