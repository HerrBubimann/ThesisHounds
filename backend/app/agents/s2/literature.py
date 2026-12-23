"""Track 4 of layer 2: literature (Pflichtliteratur, Literatur-Aktualität, Gegenpositionen).

Strict offline: the only literature database is the operator-imported, local
``LocalResearchCache`` (public metadata snapshots). Nothing is sent to OpenAlex/Crossref; that
plugin stays behind ``egress_policy`` (default OFF, ADR-002/ADR-007). Works are never guessed from
model weights.

Pflichtliteratur always checks the thesis itself: which core concepts of the research question
carry a source in the text or in the bibliography. Only the comparison with other works needs a
local snapshot. Gegenpositionen stays disabled without one.

Literatur-Aktualität is pure Python: publication years from the bibliography form an age
profile. Without an approved threshold (``s2_literature_recent_share_min``, default off) the
profile is reported as a neutral observation; only an approved threshold turns it into a hint
that the share of recent sources is low. A classic is never flagged as outdated.
"""

from __future__ import annotations

import re
from statistics import median

from pydantic import Field

from app.agents.s2.argumentation import cited_entries, word_stems
from app.agents.s2.common import S2Context
from app.assessments.finding_interfaces import S3RawFinding
from app.research.citations import extract_citations
from app.research.provider_registry import LocalResearchCache, local_reference_id
from app.schemas.domain import StrictModel

PFLICHTLITERATUR = "s2.literatur_pflicht"
AKTUALITAET = "s2.literatur_aktualitaet"
GEGENPOSITIONEN = "s2.literatur_gegenpositionen"
MAX_LITERATURE_HINTS = 3
_CRITIQUE = re.compile(
    r"\b(?:kritik|kritisch|critique|critical|limitation|limits|challenge|against|gegen|"
    r"skeptisch|scepticism|skepticism|fails?|myth|überschätzt|overrated|pitfalls?)\b",
    re.I,
)
_WORD = re.compile(r"[A-Za-zÄÖÜäöüß]{4,}")
_YEAR_PAREN = re.compile(r"\((1[5-9]\d{2}|20\d{2})[a-z]?\)")
_YEAR = re.compile(r"\b(1[5-9]\d{2}|20\d{2})[a-z]?\b")
_NORM_CUE = re.compile(r"\b(?:DIN|ISO|IEC|IEEE|DSGVO|GDPR|HGB|BGB|StGB|StuPrO|AI\s+Act)\b", re.I)
_METHOD_CUE = re.compile(
    r"\b(?:method|inhaltsanalyse|interview|umfrage|survey|design\s+science|fallstudie|"
    r"case\s+study|statistik|qualitative|quantitative|mayring|yin|hevner|cohen|fleiss)\b",
    re.I,
)
_CLASSIC_CUE = re.compile(
    r"\b(?:grundlagen|klassiker|standardwerk|handbook|foundations|principles|einführung|"
    r"popper|kuhn|shannon|turing|porter|mintzberg|mayring|yin|hevner|theisen)\b",
    re.I,
)
STRICT_OFFLINE_NOTICE = (
    "Strict-Offline-Modus aktiv: keine externen Literaturabfragen (OpenAlex/Crossref "
    "gesperrt). Der Abgleich mit Werken außerhalb der Arbeit (Pflichtliteratur, Gegenpositionen) "
    "erfordert einen lokalen Metadatenbestand oder menschliche Fachprüfung (3.1-M1)."
)
# Access dates of web sources are no publication years.
_ACCESS_DATE = re.compile(
    r"\b(?:Zugriff|abgerufen|letzter\s+Abruf|zuletzt|accessed|retrieved|Stand)\b.*", re.I | re.S
)
# Any recognizable citation: [12], (Müller, 2020), Müller (2020), vgl. ...
_CITATION = re.compile(
    r"\[\d+(?:\s*[,;–-]\s*\d+)*\]|\([^()\n]{0,80}\b(?:1[89]|20)\d{2}[a-z]?\b[^()\n]{0,40}\)"
    r"|\b(?:vgl|cf)\.",
    re.I,
)
CITATION_WINDOW = 300


_DYNAMIC_ROLES = frozenset({"STAND_DER_TECHNIK", "EMPIRIE_FALL"})


def _classify_source_roles_detailed(
    entries, ctx: S2Context, reference_year: int
) -> tuple[dict, list[dict], list, list[dict]]:
    """Classify bibliography entries by role, recognize classics & separate dynamic entries."""
    method_text = " ".join(b.text for b in ctx.section_blocks("methodik")).casefold()
    foundations_text = " ".join(
        b.text for b in (*ctx.section_blocks("einleitung"), *ctx.section_blocks("grundlagen"))
    ).casefold()
    results_text = " ".join(
        b.text for b in (*ctx.section_blocks("ergebnisse"), *ctx.section_blocks("fazit"))
    ).casefold()
    distribution: dict[str, int] = {}
    classics: list[dict] = []
    dynamic_entries: list = []
    roles = []
    for entry in entries:
        raw = entry.raw or ""
        title = entry.title or ""
        year = entry_year(entry)
        age = (reference_year - year) if year else None
        surname = ""
        m = re.match(r"^\s*(?:\[[^\]]+\]\s*)?([A-ZÄÖÜ][a-zäöüß-]{2,30})", raw)
        if m:
            surname = m.group(1).casefold()
        combined = f"{raw} {title}"
        if _NORM_CUE.search(combined):
            role = "NORM_GESETZ"
        elif re.search(r"\b(?:definition|begriffsbestimmung|glossar)\b", combined, re.I):
            role = "DEFINITION"
        elif _METHOD_CUE.search(combined) or (surname and surname in method_text):
            role = "METHODE"
        elif (age is not None and age >= 15 and _CLASSIC_CUE.search(combined)) or (
            age is not None and age >= 20 and surname and surname in foundations_text
        ):
            role = "GRUNDLAGE_KLASSIKER"
        elif surname and surname in results_text:
            role = "STAND_DER_TECHNIK"
        elif surname and surname in foundations_text:
            role = "GRUNDLAGE_KLASSIKER" if (age is not None and age >= 15) else "STAND_DER_TECHNIK"
        elif re.search(
            r"\b(?:empirisch\w*|vergleichsstudie|clinical|empirical|studie)\b", combined, re.I
        ):
            role = "EMPIRIE_FALL"
        else:
            role = "UNKLAR"
        roles.append(
            {
                "entry_id": entry.id,
                "page": entry.page,
                "year": year,
                "role": role,
                "basis": "TITLE_OR_LOCAL_CITATION_CUE"
                if role != "UNKLAR"
                else "INSUFFICIENT_CONTEXT",
                "status": "UNCONFIRMED",
                "classic_confirmed": False,
            }
        )
        distribution[role] = distribution.get(role, 0) + 1
        if role in _DYNAMIC_ROLES:
            dynamic_entries.append(entry)
        if role == "GRUNDLAGE_KLASSIKER" or (
            age is not None and age >= 15 and _CLASSIC_CUE.search(combined)
        ):
            classics.append(
                {"entry_id": entry.id, "year": year, "role": role, "flagged_outdated": False}
            )
    return distribution, classics, dynamic_entries, roles


def classify_source_roles(entries, ctx: S2Context, reference_year: int) -> tuple[dict, list[dict]]:
    """Classify bibliography entries by role & recognize classics deterministically (A3-31/32)."""
    distribution, classics, _, _ = _classify_source_roles_detailed(entries, ctx, reference_year)
    return distribution, classics


def entry_year(entry) -> int | None:
    """Parsed year, else the first (year) or bare year in the raw entry (verbatim text)."""
    if entry.year:
        return entry.year
    raw = _ACCESS_DATE.sub("", entry.raw or "")
    match = _YEAR_PAREN.search(raw) or _YEAR.search(raw)
    return int(match.group(1)) if match else None


class CoreConcept(StrictModel):
    concept: str = Field(min_length=2, max_length=80)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class ConceptList(StrictModel):
    core_concepts: list[CoreConcept] = Field(default_factory=list, max_length=5)


class CoreThesis(StrictModel):
    thesis: str = Field(min_length=2, max_length=300)
    search_terms: list[str] = Field(default_factory=list, max_length=4)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class ThesisList(StrictModel):
    core_theses: list[CoreThesis] = Field(default_factory=list, max_length=4)


SYSTEM_CONCEPTS = (
    "Derive at most five core concepts of the research question of an academic thesis. Give "
    "each concept as a short public search term in the wording of the thesis (no company or "
    "personal data) with a verbatim quote that shows the concept in the thesis."
)
SYSTEM_THESES = (
    "Extract at most four core theses of an academic thesis. For each give up to four short "
    "public search terms (no company or personal data) and a verbatim quote of the thesis."
)


def cache_available(cache: LocalResearchCache | None) -> bool:
    return cache is not None and (bool(cache.records) or cache.database is not None)


def _norm(text: str | None) -> str:
    return re.sub(r"[^\w]", "", (text or "").casefold())


def _bibliography(ctx: S2Context) -> list:
    return list(extract_citations(ctx.document)["entries"])


def _cited(record, entries, document_text: str) -> bool:
    title = _norm(record.title)
    for entry in entries:
        if record.doi and entry.doi and record.doi == entry.doi:
            return True
        if title and entry.title and _norm(entry.title) == title:
            return True
    names = record.authors[0].split(",")[0].split() if record.authors else []
    surname = names[-1] if names else ""
    if not surname or not record.year:
        return False
    # A possible author-year match suppresses a missing-source claim. It does not
    # establish DOI identity (terminal punctuation may be part of a real DOI).
    author_year = re.compile(rf"\b{re.escape(surname)}\b.{{0,30}}\b{record.year}\b", re.I)
    return bool(
        author_year.search(document_text) or any(author_year.search(e.raw or "") for e in entries)
    )


def _search(cache: LocalResearchCache, terms: list[str]) -> list:
    """Local metadata search only; terms are public words, never thesis passages."""
    words = []
    for term in terms:
        words += _WORD.findall(term)
    found, seen = [], set()
    for word in dict.fromkeys(w.casefold() for w in words):
        for record in cache.search(word):
            key = record.doi or _norm(record.title)
            if key and key not in seen:
                seen.add(key)
                found.append(record)
    return found[:20]


def _record_view(record) -> dict:
    return {
        "title": record.title[:300],
        "year": record.year,
        "doi": record.doi,
        "provider": record.provider,
        "snapshot_sha256": record.snapshot_sha256,
    }


# ----------------------------------------------------------------------------- Aktualität


def age_profile(entries, reference_year: int) -> dict:
    years = sorted(y for y in (entry_year(e) for e in entries) if y and 1000 <= y <= reference_year)
    if not years:
        return {
            "entries": len(entries),
            "with_year": 0,
            "reference_year": reference_year,
            "classics_flagged": False,
        }
    ages = [reference_year - y for y in years]
    return {
        "entries": len(entries),
        "with_year": len(years),
        "without_year": len(entries) - len(years),
        "reference_year": reference_year,
        "oldest": years[0],
        "newest": years[-1],
        "median_year": median(years),
        "years": years,
        "share_last_5_years": round(sum(a <= 5 for a in ages) / len(ages), 3),
        "share_last_10_years": round(sum(a <= 10 for a in ages) / len(ages), 3),
        "classics_flagged": False,
    }


def _age_observation(ctx: S2Context, entries, roles, profile: dict, dynamic: dict) -> list:
    """Neutral age profile while no threshold is approved: numbers and places, no judgment."""
    if not profile["with_year"]:
        return []
    by_id = {role["entry_id"]: role for role in roles}
    dated = []
    for entry in entries:
        role = by_id[entry.id]
        quote = ctx.document.pages[entry.page][entry.start : entry.end].strip()[:400]
        # Classics, norms, definitions and method works are expected to be older.
        if role["year"] and role["role"] in {*_DYNAMIC_ROLES, "UNKLAR"} and quote:
            dated.append((role["year"], entry.page, quote))
    if not dated:
        return []
    shown = [
        {"page": page, "quote": quote}
        for _, page, quote in sorted(dated)[:MAX_LITERATURE_HINTS]
        if ctx.verify(AKTUALITAET, page, quote) is not None
    ]
    if not shown:
        return []
    description = (
        f"Altersprofil der Literatur (Bezugsjahr {profile['reference_year']}): "
        f"{profile['with_year']} Einträge mit erkanntem Jahr, von {profile['oldest']} bis "
        f"{profile['newest']}, Median {profile['median_year']:.0f}. "
        f"{profile['share_last_5_years']:.0%} sind höchstens fünf, "
        f"{profile['share_last_10_years']:.0%} höchstens zehn Jahre alt."
    )
    if dynamic.get("with_year"):
        description += (
            f" Bei den {dynamic['with_year']} Quellen zu Stand der Technik und Empirie sind es "
            f"{dynamic['share_last_10_years']:.0%} mit höchstens zehn Jahren."
        )
    return [
        ctx.finding(
            AKTUALITAET,
            "3.1",
            "OBSERVATION",
            description,
            "Rein rechnerisches Altersprofil ohne Bewertung; ein Schwellenwert ist nicht "
            "freigegeben. Gezeigt sind die ältesten Einträge, die nicht als Klassiker, Norm, "
            "Definition oder Methodenwerk erkannt wurden. Ob das Alter zum Thema passt, "
            "entscheidet die Gutachter:in.",
            shown[0]["page"],
            shown[0]["quote"],
            supporting=shown[1:],
            extra={"profile": profile, "dynamic_profile": dynamic, "threshold": None},
            deterministic=True,
        )
    ]


async def literatur_aktualitaet(
    ctx: S2Context,
    cache: LocalResearchCache | None,
    *,
    reference_year: int,
    recent_share_min: float | None,
) -> tuple[list[S3RawFinding], dict]:
    entries = _bibliography(ctx)
    if not entries:
        return [], {"status": "NOT_RUN", "reason": "BIBLIOGRAPHY_NOT_LOCATED"}
    profile = age_profile(entries, reference_year)
    role_distribution, classics, dynamic_entries, roles = _classify_source_roles_detailed(
        entries, ctx, reference_year
    )
    dynamic_profile = age_profile(dynamic_entries, reference_year)
    findings: list[S3RawFinding] = []
    if recent_share_min is None:
        findings += _age_observation(ctx, entries, roles, profile, dynamic_profile)
    # Role-aware recency check (A3-31/32): classics, norms and method textbooks never trigger it.
    target_entry = dynamic_entries[0] if dynamic_entries else entries[0]
    anchor = ctx.document.pages[target_entry.page][target_entry.start : target_entry.end].strip()
    if (
        recent_share_min is not None
        and dynamic_profile.get("with_year")
        and dynamic_profile["share_last_10_years"] < recent_share_min
        and ctx.verify(AKTUALITAET, target_entry.page, anchor[:400])
    ):
        findings.append(
            ctx.finding(
                AKTUALITAET,
                "3.1",
                "QUESTION",
                f"Rollenabhängiges Altersprofil (Stand der Technik / Empirie): "
                f"{dynamic_profile['share_last_10_years']:.0%} der dynamischen Quellen sind "
                f"höchstens zehn Jahre alt (Median {dynamic_profile['median_year']}).",
                "Deterministisches rollenabhängiges Altersprofil; Grundlagenklassiker, Normen "
                "und Methodenwerke wurden ausgenommen. Die Schwelle ist ein freigegebener "
                "Konfigurationswert.",
                target_entry.page,
                anchor[:400],
                extra={
                    "profile": profile,
                    "dynamic_profile": dynamic_profile,
                    "threshold": recent_share_min,
                },
                deterministic=True,
            )
        )
    newer = []
    if cache is not None and cache_available(cache):
        for entry in entries:
            year = entry_year(entry)
            if not entry.title or not year:
                continue
            words = _WORD.findall(entry.title)[:4]
            for record in _search(cache, [" ".join(words)]) if words else []:
                if _norm(record.title) == _norm(entry.title) and (record.year or 0) > year:
                    quote = ctx.document.pages[entry.page][entry.start : entry.end].strip()[:400]
                    if ctx.verify(AKTUALITAET, entry.page, quote) is None:
                        break
                    newer.append({"entry_year": year, **_record_view(record)})
                    findings.append(
                        ctx.finding(
                            AKTUALITAET,
                            "3.1",
                            "QUESTION",
                            f"Im lokalen Literaturbestand liegt eine neuere Fassung "
                            f"({record.year}) des zitierten Werks ({year}) vor.",
                            "Abgleich mit dem lokalen, operatorseitig importierten "
                            "Metadatenbestand; ob die neuere Fassung relevant ist, entscheidet "
                            "die Gutachter:in.",
                            entry.page,
                            quote,
                            citation_ids=[local_reference_id(record)],
                            extra={"record": _record_view(record)},
                            deterministic=True,
                        )
                    )
                    break
            if len(newer) >= MAX_LITERATURE_HINTS:
                break
    return findings, {
        "status": "COMPLETED",
        "coverage": {"bibliography_entries": len(entries), "local_db": cache_available(cache)},
        "artifact": {
            "age_profile": profile,
            "dynamic_age_profile": dynamic_profile,
            "role_distribution": role_distribution,
            "roles": roles,
            "classic_status": "CANDIDATES_ONLY",
            "classics_recognized": classics,
            "newer_editions": newer,
            "threshold_active": recent_share_min is not None,
            "strict_offline_notice": ("" if cache_available(cache) else STRICT_OFFLINE_NOTICE),
        },
    }


# ----------------------------------------------------------------------------- Pflichtliteratur


def concept_sources(ctx: S2Context, concept: str, entries) -> dict:
    """Which sources does the thesis itself give for a concept? Text search, no judgment.

    A source counts if its bibliography entry names the concept or if a citation stands near a
    mention in the text. ``NO_SOURCE_FOUND`` therefore only means "not found by this search".
    """
    wanted = word_stems(concept)
    # Short terms such as "KI" or "ERP" have no stem; they are searched literally.
    word = re.compile(
        re.escape(max(sorted(wanted), key=len))
        if wanted
        else rf"(?<!\w){re.escape(concept.strip())}(?!\w)",
        re.I,
    )

    def names_concept(text: str) -> bool:
        return wanted <= word_stems(text) if wanted else bool(word.search(text))

    named = [e for e in entries if names_concept(e.raw or "")]
    mentions = cited = 0
    near: dict[str, object] = {}
    literature = {b.id for b in ctx.section_blocks("literatur")}
    for block in ctx.reading_blocks():
        if block.id in literature or not names_concept(block.text):
            continue
        for match in word.finditer(block.text):
            window = block.text[
                max(0, match.start() - CITATION_WINDOW) : match.end() + CITATION_WINDOW
            ]
            if not names_concept(window):
                continue
            mentions += 1
            sources = cited_entries(window, entries)
            near.update({e.id: e for e in sources})
            if sources or _CITATION.search(window):
                cited += 1
    if not mentions:
        status = "CONCEPT_NOT_FOUND_IN_TEXT"
    elif named or cited:
        status = "SOURCE_FOUND"
    else:
        status = "NO_SOURCE_FOUND"
    return {
        "status": status,
        "mentions": mentions,
        "cited_mentions": cited,
        "bibliography_entries": [
            {"page": e.page, "year": entry_year(e), "entry": (e.raw or "").strip()[:200]}
            for e in list({e.id: e for e in [*named, *near.values()]}.values())[:5]
        ],
    }


async def pflichtliteratur(
    ctx: S2Context, cache: LocalResearchCache | None
) -> tuple[list[S3RawFinding], dict]:
    """Core concepts of the research question against the thesis and, if present, the local DB."""
    library = cache_available(cache)
    # Checked before the model call: without a complete text and bibliography no hint is
    # possible, so the call would only spend budget.
    entries = _bibliography(ctx)
    if not ctx.document.complete or not entries:
        return [], {
            "status": "NOT_RUN",
            "reason": "NOT_VERIFIABLE" if not ctx.document.complete else "BIBLIOGRAPHY_UNCLEAR",
        }
    skeleton = {"research_core": ctx.research_core_view(), "pages": {}}
    budget = ctx.text_budget(SYSTEM_CONCEPTS, skeleton, ConceptList, 1024)
    excerpt = ctx.excerpt(("einleitung",), budget)
    if not excerpt.located and (ctx.research_core is None or ctx.research_core.empty()):
        return [], {"status": "NOT_RUN", "reason": "SECTIONS_NOT_LOCATED"}
    result = await ctx.ask(
        PFLICHTLITERATUR,
        SYSTEM_CONCEPTS,
        {**skeleton, "pages": excerpt.pages},
        ConceptList,
        max_tokens=1024,
    )
    body = "\n".join(
        b.text
        for b in ctx.structure.blocks
        if b.kind != "BIBLIOGRAPHY" and b not in ctx.section_blocks("literatur")
    )
    findings: list[S3RawFinding] = []
    concepts = []
    # Footnote numbers without brackets are lost in the text; then no search can find citations.
    citations_recognized = bool(_CITATION.search(body)) or bool(cited_entries(body, entries))
    for concept in result.core_concepts:
        if ctx.verify(PFLICHTLITERATUR, concept.page, concept.quote) is None:
            continue
        sources = concept_sources(ctx, concept.concept, entries)
        records = _search(cache, [concept.concept]) if library and cache is not None else []
        missing = [r for r in records if not _cited(r, entries, body)]
        concepts.append(
            {
                "concept": concept.concept,
                "page": concept.page,
                "thesis_sources": sources,
                "local_matches": len(records) if library else None,
                "not_cited": len(missing) if library else None,
            }
        )
        if (
            sources["status"] == "NO_SOURCE_FOUND"
            and citations_recognized
            and not missing
            and len(findings) < MAX_LITERATURE_HINTS
        ):
            findings.append(
                ctx.finding(
                    PFLICHTLITERATUR,
                    "3.1",
                    "QUESTION",
                    f"Zum Kernkonzept „{concept.concept}“ der Forschungsfrage wurde keine Quelle "
                    "gefunden: kein Literatureintrag nennt den Begriff, und an "
                    f"{sources['mentions']} Textstelle(n) steht kein Beleg in der Nähe. Worauf "
                    "stützt die Arbeit dieses Konzept?",
                    "Suche nur innerhalb der Arbeit (Wortlaut, Literaturverzeichnis, Umfeld der "
                    "Fundstellen). Eine Quelle mit anderer Begrifflichkeit kann übersehen sein. "
                    "Ob maßgebliche Standardwerke fehlen (3.1-M1), beantwortet allein die "
                    "Gutachter:in.",
                    concept.page,
                    concept.quote,
                    extra_criteria=["1.4"] if "1.4" in ctx.catalog_criteria else [],
                    extra={"thesis_sources": sources, "human_question": "3.1-M1"},
                )
            )
        for record in missing[:1]:
            if len(findings) >= MAX_LITERATURE_HINTS:
                break
            findings.append(
                ctx.finding(
                    PFLICHTLITERATUR,
                    "3.1",
                    "QUESTION",
                    f"Zum Kernkonzept „{concept.concept}“ verzeichnet der lokale "
                    f"Literaturbestand „{record.title[:200]}“ ({record.year}), das im "
                    "Literaturverzeichnis nicht erkennbar ist.",
                    "Kandidat aus dem lokalen Metadatenbestand, kein Nachweis eines "
                    "Standardwerks. Die MENSCH-Frage 3.1-M1 (fehlende maßgebliche "
                    "Standardwerke) beantwortet allein die Gutachter:in.",
                    concept.page,
                    concept.quote,
                    extra_criteria=["1.4"] if "1.4" in ctx.catalog_criteria else [],
                    citation_ids=[local_reference_id(record)],
                    extra={"record": _record_view(record), "human_question": "3.1-M1"},
                )
            )
    return findings, {
        "status": "COMPLETED",
        "reason": "" if library else "THESIS_INTERNAL_ONLY_NO_LOCAL_LITERATURE_DB",
        "coverage": {
            **excerpt.coverage(),
            "bibliography_entries": len(entries),
            "citations_recognized": citations_recognized,
            "local_db": library,
        },
        "artifact": {
            "concepts": concepts,
            "egress": "NONE_LOCAL_SNAPSHOT_ONLY",
            "strict_offline_notice": "" if library else STRICT_OFFLINE_NOTICE,
        },
    }


# ----------------------------------------------------------------------------- Gegenpositionen


async def gegenpositionen(
    ctx: S2Context, cache: LocalResearchCache | None
) -> tuple[list[S3RawFinding], dict]:
    if cache is None or not cache_available(cache):
        return [], {
            "status": "DISABLED",
            "reason": "STRICT_OFFLINE_NO_LOCAL_LITERATURE_DB",
            "artifact": {
                "egress": "BLOCKED_DEFAULT_DENY",
                "strict_offline_notice": STRICT_OFFLINE_NOTICE,
            },
        }
    entries = _bibliography(ctx)
    if not ctx.document.complete or not entries:
        return [], {
            "status": "NOT_RUN",
            "reason": "NOT_VERIFIABLE" if not ctx.document.complete else "BIBLIOGRAPHY_UNCLEAR",
        }
    skeleton = {"research_core": ctx.research_core_view(), "pages": {}}
    budget = ctx.text_budget(SYSTEM_THESES, skeleton, ThesisList, 1024)
    excerpt = ctx.excerpt(("einleitung", "ergebnisse", "fazit"), budget)
    if not excerpt.located and (ctx.research_core is None or ctx.research_core.empty()):
        return [], {"status": "NOT_RUN", "reason": "SECTIONS_NOT_LOCATED"}
    result = await ctx.ask(
        GEGENPOSITIONEN,
        SYSTEM_THESES,
        {**skeleton, "pages": excerpt.pages},
        ThesisList,
        max_tokens=1024,
    )
    body = "\n".join(
        b.text
        for b in ctx.structure.blocks
        if b.kind != "BIBLIOGRAPHY" and b not in ctx.section_blocks("literatur")
    )
    findings: list[S3RawFinding] = []
    theses = []
    for thesis in result.core_theses:
        if ctx.verify(GEGENPOSITIONEN, thesis.page, thesis.quote) is None:
            continue
        critical = [
            r
            for r in _search(cache, thesis.search_terms or [thesis.thesis])
            if _CRITIQUE.search(f"{r.title} {r.abstract or ''}")
        ]
        discussed = [
            r
            for r in critical
            if _cited(r, [], body)
            or (r.doi and r.doi.casefold() in body.casefold())
            or (_norm(r.title) and _norm(r.title) in _norm(body))
        ]
        undiscussed = [r for r in critical if r not in discussed]
        theses.append(
            {
                "thesis": thesis.thesis,
                "critical_local": len(critical),
                "body_references": len(discussed),
                "engagement": "UNCLEAR",
            }
        )
        for record in undiscussed[:1]:
            if len(findings) >= MAX_LITERATURE_HINTS:
                break
            findings.append(
                ctx.finding(
                    GEGENPOSITIONEN,
                    "3.3",
                    "QUESTION",
                    f"Kritische Position aus dem lokalen Literaturbestand („{record.title[:200]}“, "
                    f"{record.year}) zur These „{thesis.thesis[:160]}“ wird nicht erkennbar "
                    "im Haupttext referenziert.",
                    "Lokaler Kandidat. Die inhaltliche Diskussion bleibt ungeklärt.",
                    thesis.page,
                    thesis.quote,
                    extra_criteria=["2.4"] if "2.4" in ctx.catalog_criteria else [],
                    citation_ids=[local_reference_id(record)],
                    extra={"record": _record_view(record)},
                )
            )
    return findings, {
        "status": "COMPLETED",
        "coverage": {**excerpt.coverage(), "bibliography_entries": len(entries)},
        "artifact": {"theses": theses, "egress": "NONE_LOCAL_SNAPSHOT_ONLY"},
    }
