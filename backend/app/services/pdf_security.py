"""Bounded pypdf preflight and layout indicators. No URL fetching or active execution."""

import asyncio
import io
import json
import math
import os
import re
import statistics
import subprocess
import sys
from collections import Counter
from contextlib import suppress
from pathlib import Path

from pypdf import PdfReader, __version__
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, StreamObject

from app.security.injection_detection import detect_injection
from app.services.pdf_limits import MAX_PDF_BYTES

PT_PER_CM = 72.0 / 2.54
_PAGE_NUM_TEXT = re.compile(r"^(?:\d{1,3}|[IVXLCivxlc]{1,7})$")


def _font_family(base_font: str) -> str:
    """Normalise PDF /BaseFont (e.g. '/ABCDEF+TimesNewRomanPS-BoldMT' -> 'timesnewroman')."""
    name = base_font.lstrip("/")
    if "+" in name and len(name.split("+", 1)[0]) == 6:
        name = name.split("+", 1)[1]
    base = re.split(r"[-,_]", name, maxsplit=1)[0]
    cleaned = re.sub(r"(?:PS)?(?:MT|Std|Pro|Regular|Roman|Bold|Italic|Oblique|Medium)$", "", base)
    return (cleaned or base).casefold()


ACTIVE = {
    "/JavaScript",
    "/JS",
    "/OpenAction",
    "/AA",
    "/Launch",
    "/EmbeddedFiles",
    "/EF",
    "/RichMedia",
    "/XFA",
}
ACTIONS = {"/JavaScript", "/Launch", "/SubmitForm", "/ImportData", "/GoToR", "/GoToE"}


def inspect_pdf(data: bytes, *, progress=None, partial=False, max_pages=200) -> tuple[dict, dict]:
    if (
        len(data) > MAX_PDF_BYTES
        or not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)(?:\s|$)", data[:16])
        or b"%%EOF" not in data[-1024:]
    ):
        raise ValueError("PDF_SIGNATURE_OR_TRAILER_DENIED")
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted:
        raise ValueError("PDF_ENCRYPTED")
    if not 1 <= len(reader.pages) <= min(max_pages, 200):
        raise ValueError("PDF_PAGE_LIMIT")
    indicators, visited, stack = [], set(), [reader.trailer]
    nodes = 0
    while stack:
        obj = stack.pop()
        nodes += 1
        if nodes > 20000:
            raise ValueError("PDF_OBJECT_LIMIT")
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in visited:
                continue
            visited.add(key)
            obj = obj.get_object()
        if isinstance(obj, DictionaryObject):
            if ACTIVE & set(obj) or str(obj.get("/S", "")) in ACTIONS:
                raise ValueError("PDF_ACTIVE_OR_EMBEDDED_CONTENT_DENIED")
            if str(obj.get("/Type", "")) == "/EmbeddedFile":
                raise ValueError("PDF_EMBEDDED_FILE_DENIED")
            if isinstance(obj, StreamObject) and len(obj._data) > 4_000_000:
                raise ValueError("PDF_EMBEDDED_OBJECT_SIZE_DENIED")
            for key, value in obj.items():
                if key == "/URI":
                    indicators.append(
                        {
                            "kind": "EXTERNAL_LINK",
                            "section": "PDF_LINK",
                            "quote": str(value)[:600],
                            "reason": "Passive link; never fetched or followed.",
                        }
                    )
                if (
                    key in {"/Contents", "/T", "/Subject", "/Author", "/Title", "/Keywords"}
                    and isinstance(value, str)
                    and (detect_injection(value) or len(value) > 1000)
                ):
                    indicators.append(
                        {
                            "kind": "SUSPICIOUS_METADATA",
                            "section": "METADATA_OR_ANNOTATION",
                            "quote": value[:600],
                            "reason": "Untrusted metadata/annotation; not evidence of an attack.",
                        }
                    )
            stack.extend(obj.values())
        elif isinstance(obj, (ArrayObject, list)):
            stack.extend(obj)
        if len(indicators) > 200:
            raise ValueError("PDF_INDICATOR_LIMIT")
    pages, page_status, page_warnings = {}, {}, {}
    if progress:
        progress(0, len(reader.pages))
    font_weights: Counter[tuple[str, str]] = Counter()
    size_weights: Counter[float] = Counter()
    line_spacings: list[float] = []
    margins_left: list[float] = []
    margins_top: list[float] = []
    margins_bottom: list[float] = []
    printed_pages: dict[int, str] = {}
    image_area_by_page: dict[int, float] = {}
    images_total = 0
    images_framed = 0
    text_run_pages = 0
    root_obj = reader.trailer.get("/Root")
    if isinstance(root_obj, IndirectObject):
        root_obj = root_obj.get_object()
    has_explicit_labels = isinstance(root_obj, DictionaryObject) and "/PageLabels" in root_obj
    explicit_labels = reader.page_labels if has_explicit_labels else []

    for number, page in enumerate(reader.pages, 1):
        state = {"fill": (0.0, 0.0, 0.0), "render": 0, "alpha": 1.0, "clip": False}
        saved, operations, runs = [], 0, []
        body_runs: list[tuple[float, float, float, str, str, int]] = []
        hf_candidates: list[tuple[float, str]] = []
        pending_rects: list[tuple[float, float, float, float]] = []
        stroked_rects: list[tuple[float, float, float, float]] = []
        image_boxes: list[tuple[float, float, float, float]] = []
        box = page.cropbox
        box_left, box_bottom = float(box.left), float(box.bottom)
        box_right, box_top = float(box.right), float(box.top)
        page_w = max(box_right - box_left, 1.0)
        page_h = max(box_top - box_bottom, 1.0)

        def operand(
            op,
            args,
            cm,
            tm,
            state=state,
            saved=saved,
            page=page,
            pending_rects=pending_rects,
            stroked_rects=stroked_rects,
            image_boxes=image_boxes,
            number=number,
        ):
            nonlocal operations
            operations += 1
            if operations > 200000:
                raise ValueError("PDF_OPERATION_LIMIT")
            # pypdf normalizes the BI/ID/EI sequence to a single visitor operation.
            if op in {b"Do", b"BI", b"INLINE IMAGE", b"sh"}:
                page_warnings[number] = ["VISUAL_OBJECT_NOT_VERIFIED"]
            if op == b"q":
                saved.append(dict(state))
            elif op == b"Q" and saved:
                state.update(saved.pop())
            elif op == b"rg":
                state["fill"] = tuple(float(v) for v in args)
            elif op == b"g":
                state["fill"] = (float(args[0]),) * 3
            elif op == b"Tr":
                state["render"] = int(args[0])
            elif op in {b"W", b"W*"}:
                state["clip"] = True
            elif op == b"re" and len(args) == 4:
                rx, ry, rw, rh = (float(v) for v in args)
                x0 = rx * cm[0] + ry * cm[2] + cm[4]
                y0 = rx * cm[1] + ry * cm[3] + cm[5]
                x1 = (rx + rw) * cm[0] + (ry + rh) * cm[2] + cm[4]
                y1 = (rx + rw) * cm[1] + (ry + rh) * cm[3] + cm[5]
                pending_rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            elif op in {b"S", b"s", b"B", b"B*", b"b", b"b*"} and pending_rects:
                stroked_rects.extend(pending_rects)
                pending_rects.clear()
            elif op in {b"f", b"F", b"f*", b"n"}:
                pending_rects.clear()
            elif op == b"Do" and args:
                resources = page.get("/Resources", {})
                if isinstance(resources, IndirectObject):
                    resources = resources.get_object()
                xobjs = (
                    resources.get("/XObject", {}) if isinstance(resources, DictionaryObject) else {}
                )
                if isinstance(xobjs, IndirectObject):
                    xobjs = xobjs.get_object()
                xobj = xobjs.get(args[0]) if isinstance(xobjs, DictionaryObject) else None
                if isinstance(xobj, IndirectObject):
                    xobj = xobj.get_object()
                if isinstance(xobj, DictionaryObject) and str(xobj.get("/Subtype", "")) == "/Image":
                    corners = [
                        (cm[4], cm[5]),
                        (cm[0] + cm[4], cm[1] + cm[5]),
                        (cm[2] + cm[4], cm[3] + cm[5]),
                        (cm[0] + cm[2] + cm[4], cm[1] + cm[3] + cm[5]),
                    ]
                    xs, ys = [p[0] for p in corners], [p[1] for p in corners]
                    image_boxes.append((min(xs), min(ys), max(xs), max(ys)))
            elif op == b"gs":
                resources = page.get("/Resources", {})
                if isinstance(resources, IndirectObject):
                    resources = resources.get_object()
                states = resources.get("/ExtGState", {})
                if isinstance(states, IndirectObject):
                    states = states.get_object()
                resource = states.get(args[0])
                if resource:
                    state["alpha"] = float(resource.get_object().get("/ca", 1))

        def text_run(
            text,
            cm,
            tm,
            font,
            size,
            state=state,
            page=page,
            runs=runs,
            number=number,
            body_runs=body_runs,
            hf_candidates=hf_candidates,
            box_left=box_left,
            box_bottom=box_bottom,
            box_right=box_right,
            box_top=box_top,
            page_h=page_h,
        ):
            stripped = text.strip()
            if not stripped:
                return
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            reasons = []
            if size <= 1.5:
                reasons.append("UNUSUALLY_SMALL_TEXT")
            if state["render"] in {3, 7}:
                reasons.append("INVISIBLE_TEXT_RENDER_MODE")
            if state["alpha"] < 0.05:
                reasons.append("TRANSPARENT_TEXT")
            if all(v > 0.98 for v in state["fill"]):
                reasons.append("WHITE_TEXT_WHITE_BACKGROUND_NOT_VERIFIED")
            if not box_left <= x <= box_right or not box_bottom <= y <= box_top:
                reasons.append("OUTSIDE_CROPBOX")
            if state["clip"]:
                reasons.append("CLIPPING_PATH_PRESENT")
            if any(abs(x - a) < 0.1 and abs(y - b) < 0.1 and stripped != t for a, b, t in runs):
                reasons.append("POSSIBLE_OVERLAPPING_TEXT")
            runs.append((x, y, stripped))
            if reasons:
                indicators.append(
                    {
                        "kind": "HIDDEN_TEXT",
                        "page": number,
                        "section": "PDF_LAYOUT",
                        "quote": stripped[:600],
                        "reason": ",".join(reasons),
                    }
                )
                return
            # Visible text run: collect layout geometry.
            # Header/footer page numbers sit in the outer 8% strip; body prose starts at ~2.5 cm
            # (~71 pt ~= 8.4% of A4), so body text uses a narrower 5% exclusion for extreme headers.
            in_hf_band = y >= box_top - 0.08 * page_h or y <= box_bottom + 0.08 * page_h
            in_extreme_hf = y >= box_top - 0.05 * page_h or y <= box_bottom + 0.05 * page_h
            if in_hf_band and _PAGE_NUM_TEXT.fullmatch(stripped):
                hf_candidates.append((y, stripped))
            elif size >= 7.0 and len(stripped) >= 12 and not in_extreme_hf:
                raw_font = (
                    str(font.get("/BaseFont", "")) if isinstance(font, DictionaryObject) else ""
                )
                clean_font = raw_font.lstrip("/")
                if "+" in clean_font and len(clean_font.split("+", 1)[0]) == 6:
                    clean_font = clean_font.split("+", 1)[1]
                eff_size = round(abs(float(size)) * (math.hypot(cm[2], cm[3]) or 1.0) * 2) / 2
                body_runs.append(
                    (x, y, eff_size, clean_font, _font_family(raw_font), len(stripped))
                )

        try:
            pages[number] = (
                page.extract_text(visitor_operand_before=operand, visitor_text=text_run) or ""
            )
            page_status[number] = "TEXT_EXTRACTED" if pages[number].strip() else "OCR_REQUIRED"
        except Exception as exc:
            # Resource limits reject the whole document; other per-page losses remain explicit.
            if not partial or str(exc) == "PDF_OPERATION_LIMIT":
                raise
            pages[number] = ""
            page_status[number] = "NOT_VERIFIABLE"
        if sum(len(t.encode()) for t in pages.values()) > 2_000_000 or len(indicators) > 200:
            raise ValueError("PDF_EXTRACTION_LIMIT")
        if body_runs:
            text_run_pages += 1
            for _, _, eff_size, clean_font, fam, weight in body_runs:
                if fam:
                    font_weights[(fam, clean_font)] += weight
                size_weights[eff_size] += weight
            margins_left.append(round((min(r[0] for r in body_runs) - box_left) / PT_PER_CM, 2))
            max_y = max(r[1] + r[2] for r in body_runs)
            min_y = min(r[1] for r in body_runs)
            margins_top.append(round(max(0.0, box_top - max_y) / PT_PER_CM, 2))
            # Only measure bottom margin on substantially filled pages (short/chapter-end pages
            # naturally leave whitespace at the bottom and are not margin violations).
            if max_y - min_y >= 0.55 * page_h:
                margins_bottom.append(round(max(0.0, min_y - box_bottom) / PT_PER_CM, 2))
            # Line spacing from consecutive distinct y-baselines of body runs.
            dom_size = Counter({r[2]: r[5] for r in body_runs}).most_common(1)[0][0]
            ys = sorted(
                {round(r[1], 1) for r in body_runs if abs(r[2] - dom_size) <= 0.5}, reverse=True
            )
            for a, b in zip(ys, ys[1:], strict=False):
                dy = a - b
                if 0.8 * dom_size <= dy <= 3.0 * dom_size:
                    line_spacings.append(round(dy / dom_size, 3))
        if hf_candidates:
            # Prefer footer over header if both contain a page-number-like token.
            hf_candidates.sort(key=lambda item: item[0])
            printed_pages[number] = hf_candidates[0][1]
        elif has_explicit_labels and number - 1 < len(explicit_labels):
            printed_pages[number] = str(explicit_labels[number - 1])
        if image_boxes:
            page_area = page_w * page_h
            area_sum = 0.0
            for ix0, iy0, ix1, iy1 in image_boxes:
                images_total += 1
                area_sum += max(0.0, (ix1 - ix0) * (iy1 - iy0))
                if any(
                    rx0 <= ix0 + 8 and ry0 <= iy0 + 8 and rx1 >= ix1 - 8 and ry1 >= iy1 - 8
                    for rx0, ry0, rx1, ry1 in stroked_rects
                ):
                    images_framed += 1
            image_area_by_page[number] = round(min(1.0, area_sum / page_area), 3)
        if progress:
            progress(number, len(reader.pages))

    fam_totals: Counter[str] = Counter()
    fam_display: dict[str, str] = {}
    for (fam, disp), weight in font_weights.items():
        fam_totals[fam] += weight
        fam_display.setdefault(fam, disp)
    total_font_w = sum(fam_totals.values())
    top_fam = fam_totals.most_common(1)[0][0] if fam_totals else ""
    total_size_w = sum(size_weights.values())
    top_size = size_weights.most_common(1)[0][0] if size_weights else None
    size_close = (
        sum(w for s, w in size_weights.items() if abs(s - top_size) <= 0.5)
        if top_size is not None
        else 0
    )
    layout = {
        "version": "pypdf-layout.v1",
        "printed_pages": printed_pages,
        "body_font": fam_display.get(top_fam, ""),
        "body_font_family": top_fam,
        "body_font_share": round(fam_totals[top_fam] / total_font_w, 3) if total_font_w else 0.0,
        "body_size_pt": top_size,
        "body_size_share": round(size_close / total_size_w, 3) if total_size_w else 0.0,
        "line_spacing": round(statistics.median(line_spacings), 3) if line_spacings else None,
        "margin_left_cm": round(statistics.median(margins_left), 2) if margins_left else None,
        "margin_top_cm": round(statistics.median(margins_top), 2) if margins_top else None,
        "margin_bottom_cm": round(min(margins_bottom), 2) if margins_bottom else None,
        "image_area_by_page": image_area_by_page,
        "images_total": images_total,
        "images_framed": images_framed,
        "text_run_pages": text_run_pages,
    }
    return pages, {
        "version": "secure-pdf-preflight.v1",
        "parser_version": __version__,
        "indicators": indicators,
        "layout": layout,
        "ocr": "NOT_EXECUTED",
        "rendering": "NOT_EXECUTED",
        "page_status": page_status,
        "page_warnings": page_warnings,
    }


def extract_pdf_subprocess(data: bytes, *, allow_empty_candidate=False) -> dict:
    if not data.startswith(b"%PDF-") or not 0 < len(data) <= MAX_PDF_BYTES:
        raise ValueError("PDF_TYPE_OR_SIZE_DENIED")
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).with_name("pdf_worker.py")),
                *(["--allow-empty-candidate"] if allow_empty_candidate else []),
            ],
            input=data,
            capture_output=True,
            timeout=20,
            check=False,
            env=env,
        )
        if result.returncode or len(result.stdout) > 4_000_000:
            if (
                result.returncode
                and len(result.stdout) < 1000
                and json.loads(result.stdout).get("error")
                in {"PDF_ACTIVE_CONTENT", "PDF_ENCRYPTED"}
            ):
                raise ValueError(json.loads(result.stdout)["error"])
            raise ValueError("PDF_SECURITY_OR_PARSER_REJECTED")
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        raise ValueError("PDF_SECURITY_OR_PARSER_UNAVAILABLE") from None


async def extract_assessment_pdf(data: bytes, *, max_pages, deadline_seconds, progress) -> dict:
    """Same isolated worker, with bounded progress, deadline and cancellation/reaping."""
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
    process = None
    try:
        async with asyncio.timeout(deadline_seconds):
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).with_name("pdf_worker.py")),
                "--assessment-import",
                str(max_pages),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env=env,
                limit=4_000_001,
            )
            process.stdin.write(data)
            await process.stdin.drain()
            process.stdin.close()
            size, result = 0, None
            while line := await process.stdout.readline():
                size += len(line)
                if size > 4_000_000:
                    raise ValueError("PDF_EXTRACTION_LIMIT")
                message = json.loads(line)
                if message.get("event") == "progress":
                    progress(message["processed"], message["total"])
                else:
                    result = message
            await process.wait()
            if not result:
                raise ValueError("PDF_SECURITY_OR_PARSER_REJECTED")
            if result.get("error"):
                raise ValueError(result["error"])
            if process.returncode:
                raise ValueError("PDF_SECURITY_OR_PARSER_REJECTED")
            return result
    except (OSError, json.JSONDecodeError):
        raise ValueError("PDF_SECURITY_OR_PARSER_UNAVAILABLE") from None
    finally:
        if process and process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
