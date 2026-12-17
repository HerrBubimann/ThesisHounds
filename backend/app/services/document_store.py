import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.security.classification import Classification, classify
from app.security.sperrvermerk_detector import detect_sperrvermerk
from app.services.pdf_limits import MAX_PDF_BYTES
from app.services.pdf_security import extract_pdf_subprocess


class Document(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    document_id: str
    analysis_id: str = ""
    classification: Classification = Classification.RESTRICTED
    pages: dict[int, str]
    complete: bool = False
    digest: str = ""
    source_sha256: str | None = None
    extraction_version: str | None = None
    extraction_warnings: list[str] = Field(default_factory=list)
    security_inspection: dict = Field(default_factory=dict)
    imported_at: datetime | None = None
    parser_version: str | None = None
    structure_version: Literal["text-structure.v1", "text-structure.v2"] = "text-structure.v1"

    @field_validator("classification", mode="before")
    @classmethod
    def safe_classification(cls, value):
        return classify(value)

    @field_serializer("classification")
    def serialize_classification(self, value):
        # model_copy/model_construct can bypass validators; keep exports canonical and closed.
        return classify(value).value

    @property
    def sperrvermerk(self):
        return detect_sperrvermerk(self.pages)


SYNTHETIC_PAGES = {
    1: (
        "Forschungsfrage: Verbessert ein lokales Assistenzsystem die Nachvollziehbarkeit "
        "von Gutachten? Die Arbeit vergleicht manuelle und KI-gestützte Bewertungen "
        "anhand identischer Kriterien."
    ),
    2: (
        "Methodik: Es wurden sechs synthetische Arbeiten mit einem vorab definierten "
        "Kriterienraster bewertet. Es gab keine zufällige Zuteilung. "
        "Die geringe Stichprobe begrenzt die Übertragbarkeit der Ergebnisse."
    ),
    3: (
        "Ergebnisse: Belegstellen wurden mit Seitenangaben dokumentiert. "
        "Die Studie berichtet keine statistische Signifikanz. Alle Modellbefunde "
        "werden durch eine menschliche Gutachterin überprüft."
    ),
}


class DocumentStore:
    """Only server-generated synthetic documents are ingestible in this release."""

    def __init__(self, root: Path):
        if root.is_symlink():
            raise ValueError("STORE_SYMLINK_DENIED")
        self.root = root

    def path(self, run_id: str) -> Path:
        return self.root / f"{UUID(run_id)}.json"

    def create_demo(self, run_id: str) -> Document:
        encoded = json.dumps(SYNTHETIC_PAGES, ensure_ascii=False, sort_keys=True)
        document = Document(
            document_id="synthetic-demo",
            analysis_id=run_id,
            classification="PUBLIC",
            pages=dict(SYNTHETIC_PAGES),
            complete=True,
            digest=hashlib.sha256(encoded.encode()).hexdigest(),
        )
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(self.path(run_id), flags, 0o600), "w", encoding="utf-8") as stream:
            stream.write(document.model_dump_json())
        return document

    def remove(self, run_id: str) -> None:
        self.path(run_id).unlink(missing_ok=True)


class DocumentInput(BaseModel):
    """Fixed document.v1 schema, not an executable agent-supplied JSON schema."""

    document: Document
    criteria: list[str] = Field(max_length=6)


class PilotApproval(BaseModel):
    """Trusted operator input, not accepted by any HTTP endpoint."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["SYNTHETIC", "REVIEWED_PUBLIC"]
    reviewed_by: str = Field(min_length=1, max_length=100)
    reviewed_at: datetime
    provenance: str = Field(min_length=1, max_length=1000)


def checked_pilot_root(root: Path) -> Path:
    source_root = Path(__file__).resolve().parents[2]
    repository = (
        source_root.parent if (source_root.parent / "pyproject.toml").is_file() else source_root
    )
    if root.resolve().is_relative_to(repository) or any(
        p.is_symlink() for p in (root, *root.parents)
    ):
        raise ValueError("PILOT_STORAGE_BOUNDARY")
    return root


def register_pilot_pdf(root: Path, data: bytes, approval: PilotApproval) -> str:
    """Offline operator registration; a browser cannot assert public provenance."""
    root = checked_pilot_root(root)
    approval = PilotApproval.model_validate(approval.model_dump())
    if not data.startswith(b"%PDF-") or not 0 < len(data) <= MAX_PDF_BYTES:
        raise ValueError("PILOT_PDF_TYPE_OR_SIZE_DENIED")
    try:
        extracted = extract_pdf_subprocess(data)
        pages = {int(k): v for k, v in extracted["pages"].items()}
        if detect_sperrvermerk(pages).detected:
            raise ValueError("PILOT_NOTICE_REQUIRES_AUTHORIZED_REVIEW")
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("PILOT_PARSER_UNAVAILABLE_OR_REJECTED") from None
    sha = hashlib.sha256(data).hexdigest()
    if any(not text.strip() for text in pages.values()) or extracted.get(
        "security_inspection", {}
    ).get("page_warnings"):
        raise ValueError("PILOT_DOCUMENT_EXTRACTION_INCOMPLETE")
    document = Document(
        document_id="pilot-" + sha,
        pages=pages,
        complete=True,
        classification="PUBLIC",
        digest=hashlib.sha256(
            json.dumps(pages, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest(),
        source_sha256=sha,
        extraction_version=extracted["parser"],
        extraction_warnings=extracted["warnings"],
        security_inspection=extracted.get("security_inspection", {}),
        imported_at=datetime.now(UTC),
        parser_version=extracted.get("security_inspection", {}).get("parser_version"),
    )
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if len(list(root.glob("*.json"))) >= 20:
        raise ValueError("PILOT_CATALOG_LIMIT")
    wrapper = {
        "document": document.model_dump(mode="json"),
        "approval": approval.model_dump(mode="json"),
    }
    # Atomic exclusive creation, no user-controlled path/name and no overwriting approvals.
    for suffix, content in (
        (".pdf", data),
        (".json", json.dumps(wrapper, ensure_ascii=False).encode()),
    ):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(root / (sha + suffix), flags, 0o600), "wb") as stream:
            stream.write(content)
    return document.document_id


def load_pilot_document(root: Path, document_id: str, analysis_id: str) -> Document:
    document, _ = _load_pilot_document(root, document_id, analysis_id)
    return document


def approve_test_upload(root: Path, data: bytes, approval: PilotApproval) -> str:
    """Offline operator provenance approval only. Does not assert extraction success."""
    root = checked_pilot_root(root) / "upload-approvals"
    checked_pilot_root(root)
    if not 0 < len(data) <= MAX_PDF_BYTES:
        raise ValueError("PILOT_INPUT_DENIED")
    approval = PilotApproval.model_validate(approval.model_dump())
    sha = hashlib.sha256(data).hexdigest()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(root / (sha + ".json"), flags, 0o600), "w", encoding="utf-8") as f:
        f.write(approval.model_dump_json())
    return sha


def require_test_upload_approval(root: Path | None, sha: str) -> PilotApproval:
    """Client declarations never authorize document ingress; exact bytes need operator approval."""
    import re

    if root is None or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("PDF_OPERATOR_APPROVAL_REQUIRED")
    root = checked_pilot_root(root)
    approval_root = checked_pilot_root(root / "upload-approvals")
    path = approval_root / (sha + ".json")
    if path.exists():
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ValueError("PDF_OPERATOR_APPROVAL_REQUIRED")
        return PilotApproval.model_validate_json(path.read_bytes())
    # Existing operator-registered originals remain valid provenance approvals.
    path = root / (sha + ".json")
    if path.is_symlink() or path.stat().st_size > 4_000_000:
        raise ValueError("PDF_OPERATOR_APPROVAL_REQUIRED")
    return PilotApproval.model_validate(json.loads(path.read_bytes())["approval"])


def load_pilot_preview(root: Path, expected: Document) -> bytes:
    """Return the exact bytes verified against the registered document and preview policy."""
    document, data = _load_pilot_document(root, expected.document_id, expected.analysis_id)
    if document != expected or document.security_inspection.get("indicators"):
        raise ValueError("PDF_PREVIEW_REQUIRES_TEXT_FALLBACK")
    return data


def _load_pilot_document(root: Path, document_id: str, analysis_id: str) -> tuple[Document, bytes]:
    import re

    root = checked_pilot_root(root)
    if not re.fullmatch(r"pilot-[0-9a-f]{64}", document_id):
        raise ValueError("PILOT_DOCUMENT_ID_DENIED")
    sha = document_id.removeprefix("pilot-")
    path, pdf = root / (sha + ".json"), root / (sha + ".pdf")
    if any(p.is_symlink() or not p.is_file() for p in (path, pdf)):
        raise ValueError("PILOT_DOCUMENT_NOT_REGISTERED")
    if path.stat().st_size > 4_000_000 or pdf.stat().st_size > MAX_PDF_BYTES:
        raise ValueError("PILOT_DOCUMENT_SIZE_DENIED")
    wrapper = json.loads(path.read_bytes())
    data = pdf.read_bytes()
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("PILOT_DOCUMENT_SIZE_DENIED")
    PilotApproval.model_validate(wrapper["approval"])
    document = Document.model_validate(wrapper["document"])
    text_digest = hashlib.sha256(
        json.dumps(document.pages, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    if not (
        document.document_id == document_id
        and document.source_sha256 == sha
        and hashlib.sha256(data).hexdigest() == sha
        and document.digest == text_digest
        and document.classification == "PUBLIC"
        and document.extraction_version == "bounded-pypdf.v1"
        and document.security_inspection.get("version") == "secure-pdf-preflight.v1"
        and not document.sperrvermerk.detected
    ):
        raise ValueError("PILOT_DOCUMENT_INTEGRITY_DENIED")
    return document.model_copy(update={"analysis_id": analysis_id}, deep=True), data


def pilot_documents(root: Path | None) -> list[dict]:
    if root is None:
        return []
    root = checked_pilot_root(root)
    paths = sorted(root.glob("*.json"))
    if len(paths) > 20:
        raise ValueError("PILOT_CATALOG_LIMIT")
    return [
        {
            "document_id": (doc := load_pilot_document(root, "pilot-" + p.stem, "")).document_id,
            "source_sha256": doc.source_sha256,
            "pages": len(doc.pages),
        }
        for p in paths
    ]


def main():
    """Offline curator CLI. This is not an upload or approval endpoint."""
    import argparse

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--approval", type=Path, required=True)
    parser.add_argument("--approve-upload-only", action="store_true")
    args = parser.parse_args()
    try:
        if (
            args.source.is_symlink()
            or args.approval.is_symlink()
            or args.source.stat().st_size > MAX_PDF_BYTES
            or args.approval.stat().st_size > 65536
        ):
            raise ValueError("PILOT_INPUT_DENIED")
        approval = PilotApproval.model_validate_json(args.approval.read_bytes())
        if args.approve_upload_only:
            key = approve_test_upload(args.store, args.source.read_bytes(), approval)
            print(json.dumps({"status": "TEST_UPLOAD_APPROVED", "source_sha256": key}))
        else:
            key = register_pilot_pdf(args.store, args.source.read_bytes(), approval)
            print(json.dumps({"status": "PUBLIC_PILOT_REGISTERED", "document_id": key}))
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        print('{"status":"PUBLIC_PILOT_REJECTED"}')
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
