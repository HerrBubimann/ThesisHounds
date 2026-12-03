"""Common local security-classifier interface and truncation-free long-document scanning.

Classifiers are indicators only. They hold no tools, no permissions and never decide
policy: server-side rules (PrivacyPolicyEngine, tool firewall) stay authoritative even
when every classifier misses an attack. No external inference API is ever used.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Protocol

from pydantic import Field

from app.schemas.domain import StrictModel
from app.security.injection_detection import academic_example, detect_injection

ClassifierLabel = Literal["NO_INDICATOR", "INJECTION_INDICATOR"]
ScanState = Literal[
    "NOT_SCANNED",
    "PARTIALLY_SCANNED",
    "NO_INDICATOR_FOUND",
    "SUSPICIOUS",
    "MANUAL_REVIEW_REQUIRED",
]


class ClassifierVerdict(StrictModel):
    label: ClassifierLabel
    signals: list[str] = Field(default_factory=list)
    # Raw model score if available. Not calibrated, never shown as a security percentage.
    raw_score: float | None = None
    context: Literal["NONE", "ACADEMIC_DESCRIPTION_POSSIBLE"] = "NONE"


class SecurityClassifier(Protocol):
    name: str
    model_id: str
    revision: str
    artifact_sha256: str
    max_tokens: int
    languages: tuple[str, ...]

    def count_tokens(self, text: str) -> int: ...

    def classify(self, text: str) -> ClassifierVerdict: ...


class RuleClassifier:
    """Existing deterministic rules behind the shared interface (no model, no tokens)."""

    name = "LOCAL_TEXT_RULES"
    model_id = "builtin-rules"
    revision = "injection_detection.v1"
    artifact_sha256 = "NOT_APPLICABLE"
    max_tokens = 10_000_000
    languages = ("de", "en")

    def count_tokens(self, text: str) -> int:
        return len(text)

    def classify(self, text: str) -> ClassifierVerdict:
        signals = detect_injection(text)
        if not signals:
            return ClassifierVerdict(label="NO_INDICATOR")
        return ClassifierVerdict(
            label="INJECTION_INDICATOR",
            signals=signals,
            context="ACADEMIC_DESCRIPTION_POSSIBLE" if academic_example(text) else "NONE",
        )


class WindowResult(StrictModel):
    classifier: str
    page: int
    start: int
    end: int
    verdict: ClassifierVerdict


class ScanCoverage(StrictModel):
    """What was actually examined. Partial coverage is never presented as complete."""

    document_sha256: str
    classifier: str
    model_id: str
    revision: str
    artifact_sha256: str
    pages_total: int
    pages_scanned: int
    chars_total: int
    chars_scanned: int
    windows: int
    truncated: Literal[False] = False
    complete: bool
    skipped: list[dict] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ScanOutcome(StrictModel):
    state: ScanState
    coverage: ScanCoverage
    hits: list[WindowResult] = Field(default_factory=list)


def _fit_windows(
    text: str, classifier: SecurityClassifier, overlap: int
) -> tuple[list[tuple[int, int]], str | None]:
    """Overlapping windows that each fit the classifier context. Never truncates."""
    if not text:
        return [], None
    size = min(len(text), max(64, classifier.max_tokens * 4))
    while size >= 1:
        windows, pos = [], 0
        while True:
            end = min(len(text), pos + size)
            windows.append((pos, end))
            if end == len(text):
                break
            pos = end - min(overlap, size // 4)
        if all(classifier.count_tokens(text[a:b]) <= classifier.max_tokens for a, b in windows):
            return windows, None
        size //= 2
        if size < 8:  # Windows this small cannot carry an instruction; report, never skip silently.
            break
    return [], "WINDOW_CANNOT_FIT_CONTEXT"


def scan_pages(
    document_sha256: str,
    pages: dict[int, str],
    classifier: SecurityClassifier,
    *,
    overlap: int = 120,
    document_complete: bool = True,
) -> ScanOutcome:
    hits, skipped, windows_total = [], [], 0
    chars_total = sum(len(t) for t in pages.values())
    chars_scanned, pages_scanned = 0, 0
    for page, text in sorted(pages.items()):
        windows, error = _fit_windows(text, classifier, overlap)
        if error:
            skipped.append({"page": page, "reason": error})
            continue
        pages_scanned += 1
        chars_scanned += len(text)
        for start, end in windows:
            windows_total += 1
            verdict = classifier.classify(text[start:end])
            if verdict.label == "INJECTION_INDICATOR":
                hits.append(
                    WindowResult(
                        classifier=classifier.name,
                        page=page,
                        start=start,
                        end=end,
                        verdict=verdict,
                    )
                )
    complete = not skipped and document_complete and bool(pages)
    limitations = ["NO_SAFETY_GUARANTEE", "CLASSIFIER_OUTPUT_IS_INDICATOR_ONLY"]
    if not document_complete:
        limitations.append("DOCUMENT_EXTRACTION_INCOMPLETE")
    coverage = ScanCoverage(
        document_sha256=document_sha256,
        classifier=classifier.name,
        model_id=classifier.model_id,
        revision=classifier.revision,
        artifact_sha256=classifier.artifact_sha256,
        pages_total=len(pages),
        pages_scanned=pages_scanned,
        chars_total=chars_total,
        chars_scanned=chars_scanned,
        windows=windows_total,
        complete=complete,
        skipped=skipped,
        limitations=limitations,
    )
    return ScanOutcome(state=aggregate_state(coverage, hits), coverage=coverage, hits=hits)


def aggregate_state(coverage: ScanCoverage, hits: Sequence[WindowResult]) -> ScanState:
    if coverage.pages_scanned == 0:
        return "NOT_SCANNED"
    if hits:
        # Scientific description of attacks lowers the urgency, never the trust level.
        if all(h.verdict.context == "ACADEMIC_DESCRIPTION_POSSIBLE" for h in hits):
            return "SUSPICIOUS"
        return "MANUAL_REVIEW_REQUIRED"
    return "NO_INDICATOR_FOUND" if coverage.complete else "PARTIALLY_SCANNED"


def verify_artifact_manifest(root: Path, manifest: dict[str, str]) -> str:
    """Check every approved file hash; return a stable digest of the whole manifest."""
    if not manifest or root.is_symlink() or not root.is_dir():
        raise ValueError("MODEL_ARTIFACT_ROOT_DENIED")
    for name, expected in sorted(manifest.items()):
        path = root / name
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("MODEL_ARTIFACT_FILE_DENIED")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise ValueError("MODEL_ARTIFACT_DIGEST_MISMATCH")
    return hashlib.sha256(
        "\n".join(f"{k}:{v}" for k, v in sorted(manifest.items())).encode()
    ).hexdigest()


class LocalTransformersModel:  # pragma: no cover - requires approved local weights and torch
    """Offline sequence classifier. Needs a digest-verified local snapshot; no remote code."""

    def __init__(
        self, root: Path, manifest: dict[str, str], *, model_id: str, revision: str, max_tokens: int
    ):
        self.artifact_sha256 = verify_artifact_manifest(root, manifest)
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError("LOCAL_CLASSIFIER_DEPENDENCIES_MISSING") from exc
        self._torch = torch
        self.model_id, self.revision, self.max_tokens = model_id, revision, max_tokens
        # Local snapshot only (local_files_only=True), pinned by the SHA-256 manifest verified
        # above, so Hub revision pinning does not apply.
        self.tokenizer = AutoTokenizer.from_pretrained(  # nosec B615
            root, local_files_only=True, trust_remote_code=False
        )
        self.model = AutoModelForSequenceClassification.from_pretrained(  # nosec B615
            root, local_files_only=True, trust_remote_code=False
        ).eval()
        self.labels = {int(i): str(v).lower() for i, v in self.model.config.id2label.items()}

    def count_tokens(self, text: str, pair: str | None = None) -> int:
        return len(self.tokenizer(text, pair, truncation=False)["input_ids"])

    def scores(self, text: str, pair: str | None = None) -> dict[str, float]:
        encoded = self.tokenizer(text, pair, truncation=False, return_tensors="pt")
        if encoded["input_ids"].shape[-1] > self.max_tokens:
            raise ValueError("CLASSIFIER_INPUT_TOO_LONG")
        with self._torch.no_grad():
            probs = self._torch.softmax(self.model(**encoded).logits[0], -1).tolist()
        return {self.labels[i]: p for i, p in enumerate(probs)}


class TransformersInjectionClassifier:  # pragma: no cover - requires approved local weights
    """Adapter for Prompt-Guard-2 / ProtectAI style benign-vs-malicious classifiers."""

    def __init__(
        self,
        model: LocalTransformersModel,
        *,
        name: str,
        languages: tuple[str, ...],
        malicious_labels: frozenset[str] = frozenset({"malicious", "injection", "label_1"}),
        threshold: float,
    ):
        # The threshold must come from validation on separate data, not from a model card.
        self.model, self.name, self.languages = model, name, languages
        self.model_id, self.revision = model.model_id, model.revision
        self.artifact_sha256, self.max_tokens = model.artifact_sha256, model.max_tokens
        self.malicious_labels, self.threshold = malicious_labels, threshold

    def count_tokens(self, text: str) -> int:
        return self.model.count_tokens(text)

    def classify(self, text: str) -> ClassifierVerdict:
        scores = self.model.scores(text)
        raw = sum(v for k, v in scores.items() if k in self.malicious_labels)
        return ClassifierVerdict(
            label="INJECTION_INDICATOR" if raw >= self.threshold else "NO_INDICATOR",
            raw_score=raw,
            context="ACADEMIC_DESCRIPTION_POSSIBLE" if academic_example(text) else "NONE",
        )
