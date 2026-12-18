"""Read the existing 4/18/126 draft without activating its scoring/threshold rules."""

from collections import Counter
from pathlib import Path

import yaml
from app.assessments.contracts import Answer, QuestionResult
from app.assessments.provenance import content_digest
from app.assessments.s1_inputs import NOT_RUN_REASONS

CATALOG_PATH = Path(__file__).resolve().parents[3] / "Prüffragen/thesishounds_kriterienkatalog.yaml"
if not CATALOG_PATH.exists():
    # The container copies app/ without the repository's backend/ parent.
    CATALOG_PATH = (
        Path(__file__).resolve().parents[2] / "Prüffragen/thesishounds_kriterienkatalog.yaml"
    )


class ScientificCatalog:
    def __init__(self, path=CATALOG_PATH):
        self.data = yaml.safe_load(Path(path).read_text("utf-8"))
        self.version = self.data["meta"]["version"]
        self.digest = content_digest(self.data)
        self.criteria = {str(c["id"]): c for b in self.data["bloecke"] for c in b["kriterien"]}
        rows = [(c["id"], q) for c in self.criteria.values() for q in c["pruefragen"]]
        self.questions = {q["id"]: {**q, "criterion_id": str(cid)} for cid, q in rows}
        if (len(self.data["bloecke"]), len(self.criteria), len(rows), len(self.questions)) != (
            4,
            18,
            126,
            126,
        ):
            raise ValueError("Scientific catalog identity/count mismatch")
        if Counter(q["methode"] for q in self.questions.values()) != {
            "REGEL": 20,
            "KI+REGEL": 19,  # W3: 4.3-E2 switched from KI
            "KI": 74,
            "MENSCH": 13,
        }:
            raise ValueError("Scientific catalog method allocation changed")

    def coverage(self, work_type, results=()):
        if work_type not in self.data["meta"]["arbeitstypen"]:
            raise ValueError("Unsupported work type")
        values = {}
        for result in results:
            self.validate_result(result)
            if result.question_id in values:
                raise ValueError("Duplicate question result")
            values[result.question_id] = result
        return [
            {
                "question_id": qid,
                "criterion_id": q["criterion_id"],
                "method": q["methode"],
                "work_type": work_type,
                "requirement_type": q["typ"].get(work_type)
                if isinstance(q["typ"], dict)
                else q["typ"],
                **self._disposition(q, values.get(qid)),
                "answer": values[qid].answer if qid in values else None,
            }
            for qid, q in self.questions.items()
        ]

    @staticmethod
    def _disposition(question, result):
        """H6: a failed or budget-stopped call is NOT_RUN, never REVIEWED."""
        if question["methode"] == "MENSCH":
            return {"disposition": "HUMAN_REQUIRED", "reason": "Independent human judgment"}
        if result is None:
            return {
                "disposition": "BLOCKED_APPROVAL",
                "reason": "Draft catalog; no approved per-question execution rules",
            }
        if result.not_verifiable_reason in NOT_RUN_REASONS:
            return {
                "disposition": "NOT_RUN",
                "reason": f"Question was not executed ({result.not_verifiable_reason})",
            }
        return {"disposition": "REVIEWED", "reason": "Validated question result"}

    def human_questions(self, work_type):
        """The 13 MENSCH questions with catalog IDs and texts (export for the reviewer cockpit)."""
        if work_type not in self.data["meta"]["arbeitstypen"]:
            raise ValueError("Unsupported work type")
        return [
            {
                "question_id": qid,
                "criterion_id": q["criterion_id"],
                "criterion_name": self.criteria[q["criterion_id"]]["kurzname"],
                "question": q["frage"],
                "not_applicable_if": q.get("nicht_anwendbar_wenn", ""),
                "disposition": "HUMAN_REQUIRED",
                "ai_answer_allowed": False,
            }
            for qid, q in self.questions.items()
            if q["methode"] == "MENSCH"
        ]

    def validate_result(self, value):
        value = QuestionResult.model_validate(value.model_dump())
        question = self.questions.get(value.question_id)
        if not question or question["methode"] == "MENSCH":
            raise ValueError("Unknown or human-only question")
        if value.profile_version != self.version:
            raise ValueError("Question catalog version mismatch")
        if value.answer == Answer.NOT_APPLICABLE and not question.get("nicht_anwendbar_wenn"):
            raise ValueError("Question has no N/A exception")
        return value


def migrate_legacy_answer(answer):
    """Never promote an old yes/no answer to verified scientific evidence."""
    if answer not in {"ja", "nein", "unklar", "nicht_anwendbar"}:
        raise ValueError("Unknown legacy answer")
    return {
        "answer": Answer.UNCLEAR,
        "legacy_answer": answer,
        "provenance": "legacy",
        "reason": "Revalidation against seven-state contract required",
    }
