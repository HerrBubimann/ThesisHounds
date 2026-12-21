"""Opt-in self-hosted LanguageTool suggestions; no cloud URL, correction or grade effect."""

import asyncio
import json
import re

import httpx

from app.llm.errors import LLMError
from app.security.classification import Classification, classify
from app.services.document_intelligence import structure_document

LOCAL_CHECK_URL = "http://127.0.0.1:8081/v2/check"
# Per page instead of one global budget: a long thesis keeps its partial result.
PAGE_TIMEOUT_SECONDS = 15
PAGE_CONCURRENCY = 4


class LocalLanguageTransport(httpx.AsyncBaseTransport):
    def __init__(self):
        self.transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)

    async def handle_async_request(self, request):
        if str(request.url) != LOCAL_CHECK_URL or request.method != "POST":
            raise LLMError(403, "LANGUAGE_TOOL_TARGET_DENIED")
        return await self.transport.handle_async_request(request)

    async def aclose(self):
        await self.transport.aclose()


def python_offset(text, units):
    """LanguageTool uses UTF-16 offsets; preserve Python original-page positions."""
    if type(units) is not int or units < 0:
        raise ValueError("LANGUAGE_TOOL_OFFSET_DENIED")
    used = 0
    for index, ch in enumerate(text):
        if used == units:
            return index
        used += 2 if ord(ch) > 0xFFFF else 1
    if used == units:
        return len(text)
    raise ValueError("LANGUAGE_TOOL_OFFSET_DENIED")


QUOTED = re.compile(r'„[^“\n]{1,2000}“|“[^”\n]{1,2000}”|"[^"\n]{1,2000}"')
CODE_OR_FORMULA = re.compile(
    r"```[\s\S]{0,4000}?```|`[^`\n]{1,500}`|\$\$[\s\S]{0,1000}?\$\$|\$[^$\n]{1,300}\$"
)
# Catalog 4.3-K1/E1: count spelling, grammar and punctuation categories only (no style/typography).
COUNTED_CATEGORIES = frozenset(
    {
        "TYPOS",
        "GRAMMAR",
        "PUNCTUATION",
        "CASING",
        "COMPOUNDING",
        "CONFUSED_WORDS",
        "RECHTSCHREIBUNG",
        "GRAMMATIK",
        "ZEICHENSETZUNG",
        "GROSS_KLEINSCHREIBUNG",
    }
)
EXCLUDED_ISSUE_TYPES = frozenset({"style", "locale-violation", "register", "non-conformance"})


def is_counted_match(match: dict) -> bool:
    """True if a LanguageTool match belongs to spelling, grammar or punctuation."""
    rule = match.get("rule")
    if not isinstance(rule, dict):
        return True
    category = rule.get("category")
    category_id = category.get("id") if isinstance(category, dict) else None
    if isinstance(category_id, str) and category_id.strip():
        return category_id.strip().upper() in COUNTED_CATEGORIES
    issue_type = rule.get("issueType")
    if isinstance(issue_type, str) and issue_type.strip():
        return issue_type.strip().lower() not in EXCLUDED_ISSUE_TYPES
    return True


async def post_check(client, text, language):
    """One bounded POST to the local server. Raises ValueError on any limit or schema breach."""
    async with client.stream(
        "POST",
        LOCAL_CHECK_URL,
        data={"text": text, "language": language, "enabledOnly": "false"},
    ) as response:
        if response.status_code != 200:
            raise ValueError("LOCAL_LANGUAGE_TOOL_UNAVAILABLE")
        raw = bytearray()
        async for data in response.aiter_bytes():
            raw.extend(data)
            if len(raw) > 1_000_000:
                raise ValueError("LANGUAGE_TOOL_RESPONSE_LIMIT")
    matches = json.loads(raw).get("matches", [])
    if not isinstance(matches, list) or len(matches) > 1000:
        raise ValueError("LANGUAGE_TOOL_MATCH_LIMIT")
    return matches


class LocalLanguageTool:
    def __init__(self, *, enabled=False, transport=None):
        self.enabled, self.transport = enabled, transport

    async def check_pages(
        self,
        pages,
        *,
        classification,
        language="de-DE",
        terminology=(),
        max_pages=60,
        min_chars=500,
    ):
        """Count language findings per page (catalog 4.3). Bounded, local, no grade effect.

        Only pages with at least ``min_chars`` of text count as text pages. TODO(OF-07): the text
        part definition is open. ``complete`` is True only if every text page was fully checked.
        Quoted passages and ``terminology`` are not counted.
        """
        result = {
            "status": "DISABLED",
            "pages": {},
            "matches": [],
            "quote_counts": {},
            "pages_total": 0,
            "pages_checked": 0,
            "complete": False,
            "counted_categories": sorted(COUNTED_CATEGORIES),
            "skipped_style_matches": 0,
            "text_part_definition": "ALL_PAGES_WITH_TEXT",
            "automatic_grade_effect": False,
            "model_inference": False,
        }
        if not self.enabled:
            return result
        if classify(classification) != Classification.PUBLIC:
            raise LLMError(403, "LANGUAGE_TOOL_PRIVATE_PROCESSING_NOT_RELEASED")
        if language not in {"de-DE", "en-US", "en-GB"}:
            raise LLMError(422, "LANGUAGE_TOOL_LANGUAGE_DENIED")
        text_pages = {p: t for p, t in sorted(pages.items()) if len(t.strip()) >= min_chars}
        result["pages_total"] = len(text_pages)
        selected = list(text_pages.items())[:max_pages]
        truncated = len(selected) < len(text_pages)
        semaphore = asyncio.Semaphore(PAGE_CONCURRENCY)

        async def check_page(client, page, text):
            """One page: its own timeout, so one slow page cannot discard the others."""
            async with semaphore, asyncio.timeout(PAGE_TIMEOUT_SECONDS):
                matches = await post_check(client, text, language)
            skipped_spans = [m.span() for m in QUOTED.finditer(text)] + [
                m.span() for m in CODE_OR_FORMULA.finditer(text)
            ]
            counted, skipped_style = [], 0
            for match in matches:
                offset, length = match["offset"], match["length"]
                if type(offset) is not int or type(length) is not int or length <= 0:
                    raise ValueError("LANGUAGE_TOOL_OFFSET_DENIED")
                if not is_counted_match(match):
                    skipped_style += 1
                    continue
                start = python_offset(text, offset)
                end = python_offset(text, offset + length)
                quote = text[start:end]
                if quote in terminology or any(a <= start and end <= b for a, b in skipped_spans):
                    continue
                rule_id = str(match.get("rule", {}).get("id", "UNKNOWN"))[:100]
                counted.append((start, end, quote, rule_id))
            return counted, skipped_style

        prepared = []
        for page, text in selected:
            if len(text) > 15000:
                text, truncated = text[:15000], True
            prepared.append((page, text))
        failed = 0
        service_down = False
        try:
            async with httpx.AsyncClient(
                transport=self.transport or LocalLanguageTransport(),
                follow_redirects=False,
                trust_env=False,
                timeout=5,
            ) as client:
                outcomes = await asyncio.gather(
                    *(check_page(client, page, text) for page, text in prepared),
                    return_exceptions=True,
                )
        except httpx.HTTPError:
            outcomes, service_down = [], True
        # Aggregate in page order (deterministic). A failed page stays unchecked, the rest counts.
        for (page, _), outcome in zip(prepared, outcomes, strict=False):
            if isinstance(outcome, asyncio.CancelledError):
                raise outcome
            if isinstance(outcome, httpx.HTTPError):
                service_down = True
            if isinstance(outcome, BaseException):
                failed += 1
                continue
            counted, skipped_style = outcome
            result["skipped_style_matches"] += skipped_style
            for start, end, quote, rule_id in counted:
                if quote in result["quote_counts"] or len(result["quote_counts"]) < 2000:
                    result["quote_counts"][quote] = result["quote_counts"].get(quote, 0) + 1
                if len(result["matches"]) < 100:
                    result["matches"].append(
                        {
                            "page": page,
                            "start": start,
                            "end": end,
                            "quote": quote,
                            "rule_id": rule_id,
                        }
                    )
            result["pages"][page] = len(counted)
        if service_down or not result["pages"]:
            return {
                **result,
                "status": "UNAVAILABLE_REQUIRES_HUMAN",
                "pages": {},
                "matches": [],
                "quote_counts": {},
            }
        # Failed pages leave the result incomplete: it is reported, never extrapolated as complete.
        truncated = truncated or failed > 0
        return {
            **result,
            "status": "COMPLETED_PAGE_CHECK",
            "pages_checked": len(result["pages"]),
            "complete": not truncated and len(result["pages"]) == len(text_pages),
        }

    async def check(self, document, criterion, *, language="de-DE", terminology=()):
        result = {
            "status": "DISABLED",
            "criterion_id": criterion.id,
            "suggestions": [],
            "analysis_id": document.analysis_id,
            "document_id": document.document_id,
            "classification": document.classification,
            "automatic_grade_effect": False,
            "original_changed": False,
            "model_inference": False,
        }
        if not self.enabled:
            return result
        if criterion.category != "formal" or "language" not in criterion.local_checks:
            return {**result, "status": "NOT_APPLICABLE_TO_CONFIGURED_CRITERION"}
        if classify(document.classification) != Classification.PUBLIC:
            raise LLMError(403, "LANGUAGE_TOOL_PRIVATE_PROCESSING_NOT_RELEASED")
        if language not in {"de-DE", "en-US", "en-GB"}:
            raise LLMError(422, "LANGUAGE_TOOL_LANGUAGE_DENIED")
        structure = structure_document(document)
        blocks, used = [], 0
        for block in structure.blocks:
            if block.kind != "PARAGRAPH" or not block.reliable:
                continue
            if len(blocks) >= 20 or used + len(block.text) > 12000:
                break
            used += len(block.text)
            blocks.append(block)
        try:
            async with (
                asyncio.timeout(15),
                httpx.AsyncClient(
                    transport=self.transport or LocalLanguageTransport(),
                    follow_redirects=False,
                    trust_env=False,
                    timeout=5,
                ) as client,
            ):
                for block in blocks:
                    async with client.stream(
                        "POST",
                        LOCAL_CHECK_URL,
                        data={
                            "text": block.text,
                            "language": language,
                            "enabledOnly": "false",
                        },
                    ) as response:
                        if response.status_code != 200:
                            raise ValueError("LOCAL_LANGUAGE_TOOL_UNAVAILABLE")
                        raw = bytearray()
                        async for data in response.aiter_bytes():
                            raw.extend(data)
                            if len(raw) > 1_000_000:
                                raise ValueError("LANGUAGE_TOOL_RESPONSE_LIMIT")
                    payload = json.loads(raw)
                    matches = payload.get("matches", [])
                    if not isinstance(matches, list) or len(matches) > 1000:
                        raise ValueError("LANGUAGE_TOOL_MATCH_LIMIT")
                    for match in matches:
                        offset, length = match["offset"], match["length"]
                        if type(offset) is not int or type(length) is not int or length <= 0:
                            raise ValueError("LANGUAGE_TOOL_OFFSET_DENIED")
                        start = python_offset(block.text, offset)
                        end = python_offset(block.text, offset + length)
                        quote = block.text[start:end]
                        # Quoted passages, code/formula-like text and accepted terminology
                        # are not mechanically criticized by general language rules.
                        if quote in terminology or any(
                            c in block.text for c in ('"', "„", "“", "$", "`")
                        ):
                            continue
                        result["suggestions"].append(
                            {
                                "page": block.page,
                                "start": block.start + start,
                                "end": block.start + end,
                                "quote": quote,
                                "rule_id": str(match.get("rule", {}).get("id", "UNKNOWN"))[:100],
                                "message": str(match.get("message", ""))[:600],
                                "status": "CANDIDATE_REQUIRES_HUMAN",
                                "origin": "LOCAL_RULE_ENGINE",
                            }
                        )
                        if len(result["suggestions"]) >= 100:
                            return {**result, "status": "PARTIAL_SUGGESTION_LIMIT"}
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError):
            return {**result, "status": "UNAVAILABLE_REQUIRES_HUMAN"}
        return {
            **result,
            "status": "COMPLETED_BOUNDED_TEXT_CHECK",
            "checked_characters": used,
            "complete_document_check": False,
        }
