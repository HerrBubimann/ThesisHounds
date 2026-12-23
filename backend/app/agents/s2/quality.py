"""Track 3 of layer 2: quality and balance (Zahlen-Konsistenz, Stärken-Agent).

Zahlen-Konsistenz fuses the existing deterministic ``routine_checks.numerical_consistency``
(regex + Decimal, context guardrail) with one bounded model call that only assigns the
experiment/model/dataset/split context to metric mentions whose context the regex could not
determine. All arithmetic stays in Python ``Decimal``; chart pixels are never interpreted. A
metric conflict is reported only for identical, verified context.

The Stärken-Agent searches positively across all four blocks under the same evidence duty as
criticism; its findings are STRENGTH and therefore always routed through Gate 2a and 2b.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from pydantic import Field

from app.agents.s2.common import S2_AGENT_SPECS, S2Context, json_bytes
from app.assessments.finding_interfaces import CalculationClaim, S3RawFinding
from app.assessments.routine_checks import numerical_consistency
from app.schemas.domain import StrictModel
from app.validation.numeric_checks import COUNT_TOKEN, check_percentage_statements

ZAHLEN_KONSISTENZ = "s2.zahlen_konsistenz"
STAERKEN = "s2.staerken"
MAX_STRENGTHS = 6
MAX_STRENGTHS_PER_BLOCK = 2
_PERCENT = re.compile(r"(?<![\d,.])(\d{1,3}(?:[.,]\d{1,4})?)\s*(?:%|Prozent)")
# Words that state a distribution. "insgesamt", "zusammen" or a single "Anteil" alone do not:
# they also introduce time series and multiple answers.
_DISTRIBUTION_CUE = re.compile(
    r"\b(?:Summe|summier(?:en|t)(?:\s+sich)?|verteil(?:en|t|ten|te)\s+sich|(?:Prozent)?anteilen?|"
    r"(?:Prozent)?anteile|zusammen\s+(?:ergeben|bilden|machen|betragen)|"
    r"set(?:zt|zen)\s+sich\s+zusammen)\b",
    re.I,
)
_SUM_STATEMENT = re.compile(r"\b(?:Summe|summier(?:en|t))\b", re.I)
# A development over time or multiple answers never has to add up to 100 %.
_SERIES_CUE = re.compile(
    r"\b(?:stieg\w*|steig\w*|gestiegen|anstieg\w*|sank\w*|sink\w*|gesunken|fiel\w*|gefallen|"
    r"wuchs\w*|wächst|gewachsen|erhöh\w*|verringer\w*|reduzier\w*|zunahm\w*|abnahm\w*|"
    r"gesteigert|verbesser\w*|verschlechter\w*|entwickel\w*|veränder\w*|"
    r"mehrfach(?:nennung|antwort|auswahl)\w*)\b"
    r"|\bvon\s+\d{1,3}(?:[.,]\d+)?\s*(?:%|Prozent)\s+(?:auf|über|bis|zu)\b",
    re.I,
)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
# Same count tokens as numeric_checks._RATIO, so "1.000.000" is one operand (B2).
_RATIO_PAIR = re.compile(
    rf"\b({COUNT_TOKEN})\s+(?:von|out of|of)\s+(?:insgesamt\s+)?({COUNT_TOKEN})\b", re.I
)
_MODIFIER_WORD = (
    r"(?!(?:und|oder|bis|auf|von|aus|mit|für|bei|als|wurden|wurde|waren|sind|"
    r"hat|haben|zeigt|zeigen|ergab|ergaben|betrug|betrugen|entsprechen|waren)\b)"
    r"[A-Za-zÄÖÜäöüß]{3,}"
)
_ENTITY_COUNT = re.compile(
    rf"(?<!Jahr\s)(?<!Jahre\s)\b(?P<num>\d{{1,3}}(?:\.\d{{3}})+|\d{{2,7}})(?!\s*(?:%|Prozent))\s+"
    rf"(?:{_MODIFIER_WORD}\s+){{0,2}}(?:[A-Za-zÄÖÜäöüß]+-)?(?P<entity>Tickets?|Teilnehmende[rn]?|"
    r"Teilnehmer[n]?|Probanden|Befragte[rn]?|Interviews?|Unternehmen|Kunden|"
    r"Datensätze[n]?|Dokumente[n]?|Fälle[n]?)\b",
    re.I,
)
_SAMPLE_N = re.compile(r"(?:^|[\s(,;:])[nN]\s*=\s*(?P<num>\d{1,3}(?:\.\d{3})+|\d{2,7})\b")
_ENTITY_NORM: dict[str, str] = {
    "ticket": "tickets",
    "tickets": "tickets",
    "teilnehmende": "teilnehmende",
    "teilnehmenden": "teilnehmende",
    "teilnehmender": "teilnehmende",
    "teilnehmer": "teilnehmende",
    "teilnehmern": "teilnehmende",
    "probanden": "teilnehmende",
    "befragte": "teilnehmende",
    "befragten": "teilnehmende",
    "befragter": "teilnehmende",
    "interview": "interviews",
    "interviews": "interviews",
    "unternehmen": "unternehmen",
    "kunden": "kunden",
    "datensätze": "datensaetze",
    "datensätzen": "datensaetze",
    "dokumente": "dokumente",
    "dokumenten": "dokumente",
    "fälle": "faelle",
    "fällen": "faelle",
}
_SUBGROUP_CUE = re.compile(
    r"\b(?:davon|darunter|teilmenge|gruppe\s*[a-z0-9]|trainings|testdaten|validierung|"
    r"phase\s*[0-9ivx]+|iteration|zyklus|szenario|standort|abteilung|jahr\s*\d{4}|"
    r"vorjahr|monat|quartal|woche|pro\s+tag|je\s+abteilung|ungefähr|circa|ca\.?|etwa|"
    r"rund|mindestens|höchstens|über|mehr\s+als|bis\s+zu|von\s+\d+)\b",
    re.I,
)
_SENTENCE_ABBREV = re.compile(
    r"\b(?:z\.\s*B|d\.\s*h|u\.\s*a|vgl|ca|bzw|usw|etc|Abb|Tab|Kap|Nr|S|Dr|Prof|et\s+al)\.",
    re.I,
)
_FLATTERY_ONLY = re.compile(
    r"^\s*(?:eine\s+)?(?:sehr\s+|insgesamt\s+|durchweg\s+)?"
    r"(?:gute|gelungene|starke|tolle|überzeugende|ausgezeichnete|hervorragende|solide)"
    r"\s+(?:arbeit|darstellung|leistung|ausführung|struktur|qualität|thesis)\b[^a-zäöüß0-9]*$",
    re.I,
)
_HOLLOW_PRAISE_PHRASES = re.compile(
    r"^\s*(?:alles\s+(?:sehr\s+)?gut|sehr\s+gut|gut\s+gemacht|keine\s+mängel|"
    r"rundum\s+gelungen|einwandfrei)\s*[.!]?\s*$",
    re.I,
)
CONTEXT_KEYS = ("experiment", "model", "dataset", "split", "aggregation")


class MetricContext(StrictModel):
    mention_id: str = Field(min_length=1, max_length=60)
    experiment: str = Field(default="", max_length=60)
    model: str = Field(default="", max_length=60)
    dataset: str = Field(default="", max_length=60)
    split: str = Field(default="", max_length=60)
    aggregation: str = Field(default="", max_length=60)
    context_quote: str = Field(default="", max_length=400)


class MetricContextBatch(StrictModel):
    metric_contexts: list[MetricContext] = Field(default_factory=list, max_length=16)


class Strength(StrictModel):
    criterion_id: str = Field(pattern=r"^[1-4]\.[1-6]$")
    description: str = Field(min_length=1, max_length=500)
    rationale: str = Field(min_length=1, max_length=600)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class StrengthList(StrictModel):
    strengths: list[Strength] = Field(default_factory=list, max_length=8)


SYSTEM_CONTEXT = (
    "You assign the experimental context to metric mentions of an academic thesis. For each "
    "mention id give experiment, model, dataset, split and aggregation exactly as named in the "
    "surrounding text (empty if not stated) and a verbatim context quote from that text. Do not "
    "compute or compare values."
)
SYSTEM_STRENGTHS = (
    "You look for genuine strengths of an academic thesis across all four blocks of the DHBW "
    "assessment form (1 topic and structure, 2 content and method, 3 literature, 4 form). Each "
    "strength needs the DHBW criterion id (e.g. 2.2) and a verbatim quote. The same evidence "
    "duty as for criticism applies. Return one checkable sentence per strength, strongest first."
)


# ----------------------------------------------------------------------------- Zahlen


def _dec(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", "."))
    except InvalidOperation:
        return None


def percent_sum_issues(pages: dict[int, str]) -> list[dict]:
    """A stated distribution must add up to 100 %; time series and multiple answers need not."""
    issues = []
    for page, text in sorted(pages.items()):
        for sentence in re.finditer(r"[^.!?\n]+(?:[.,]\d[^.!?\n]*)*[.!?]?", text):
            body = sentence.group()
            matches = list(_PERCENT.finditer(body))
            raw_tokens = [m.group(1) for m in matches]
            values = [Decimal(tok.replace(",", ".")) for tok in raw_tokens]
            stated = re.search(
                r"(?:(?:Summe|summieren\s+sich\s+auf)\D{0,12}|"
                r"(?:total|insgesamt)\s*(?:auf|von|bei|sind|=|:)?\s*)(\d{2,3}(?:[.,]\d+)?)\s*%",
                body,
                re.I,
            )
            if not _DISTRIBUTION_CUE.search(body):
                continue
            if (
                not stated
                and not _SUM_STATEMENT.search(body)
                and (_SERIES_CUE.search(body) or len(set(_YEAR.findall(body))) > 1)
            ):
                continue
            parts = list(values)
            part_tokens = list(raw_tokens)
            stated_val: Decimal | None = None
            if stated:
                stated_val = _dec(stated.group(1))
                for idx, token in enumerate(matches):
                    if token.start(1) == stated.start(1):
                        parts.pop(idx)
                        part_tokens.pop(idx)
                        break
            places = (
                max(
                    (len(tok.replace(",", ".").split(".")[1]) if re.search(r"[.,]", tok) else 0)
                    for tok in raw_tokens
                )
                if raw_tokens
                else 0
            )
            if len(parts) >= 3 or (len(parts) == 2 and stated_val is not None):
                tolerance = sum(
                    (
                        Decimal("0.5").scaleb(-len(t.replace(",", ".").partition(".")[2]))
                        for t in part_tokens
                    ),
                    Decimal(0),
                )
                total = sum(parts, Decimal(0))
                target = Decimal(100)
                mismatch_100 = abs(total - target) > tolerance
                mismatch_stated = stated_val is not None and abs(total - stated_val) > tolerance
                if mismatch_100 or mismatch_stated:
                    issues.append(
                        {
                            "page": page,
                            "start": sentence.start(),
                            "end": sentence.end(),
                            "quote": body.strip(),
                            "parts": part_tokens,
                            "sum": str(total),
                            "claimed_total": str(
                                stated_val if mismatch_stated and not mismatch_100 else target
                            ),
                            "tolerance": str(tolerance),
                        }
                    )
            elif (
                stated_val is not None
                # W7: only an explicit sum statement ("summieren sich auf", "Summe") claims a
                # distribution; a single share ("Der Anteil liegt insgesamt bei 85 %") does not.
                and re.search(r"\b(?:Summe|summieren\s+sich)\b", body, re.I)
                and abs(stated_val - Decimal(100)) > Decimal("0.5") * Decimal(10) ** -places
            ):
                tol = Decimal("0.5") * Decimal(10) ** -places
                issues.append(
                    {
                        "page": page,
                        "start": sentence.start(),
                        "end": sentence.end(),
                        "quote": body.strip(),
                        "parts": [],
                        "sum": str(stated_val),
                        "claimed_total": "100",
                        "tolerance": str(tol),
                    }
                )
    return issues


def _split_sentences_safe(text: str) -> list[str]:
    """Split text into sentences without breaking on German abbreviations or thousand dots."""
    out: list[str] = []
    for line in text.splitlines():
        raw = line.strip()
        if not raw:
            continue
        masked = _SENTENCE_ABBREV.sub(lambda match: match.group().replace(".", " "), raw)
        start = 0
        for match in re.finditer(r"(?<=[.!?])\s+", masked):
            out.append(raw[start : match.start()].strip())
            start = match.end()
        if raw[start:].strip():
            out.append(raw[start:].strip())
    return out


def _dec_count(raw: str) -> Decimal | None:
    """Parse integer/German thousand-separated counts (e.g. '120', '1.200') into Decimal."""
    cleaned = raw.replace(".", "") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", raw) else raw
    return _dec(cleaned)


def entity_count_conflicts(pages: dict[int, str]) -> list[dict]:
    """Detect conflicting total entity counts across pages in Python Decimal (A3-26, A3-27).

    Catches discrepancies like '120 Tickets' vs. '150 Tickets', '1.200' vs. '1.500 Datensätze',
    or 'n = 120' vs. 'n = 150', while suppressing subgroup, approximation ('ca.', 'rund') or
    time-slice counts so rounding/context differences do not produce false alarms.
    """
    by_entity: dict[tuple[str, tuple[str, ...]], list[dict]] = {}
    context = re.compile(
        r"\b(?:19\d{2}|20\d{2}|januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember|einkauf|vertrieb|produktion|buchhaltung|marketing|support|personal|(?:run|seed|fold|lauf)\s*\d+)\b",
        re.I,
    )

    def window(text, match):
        return text[max(0, match.start() - 180) : match.end() + 180]

    for page, text in sorted(pages.items()):
        for body in _split_sentences_safe(text):
            if len(body) < 12 or _SUBGROUP_CUE.search(body):
                continue
            scope = tuple(sorted(context.findall(body.casefold())))
            matches = list(_ENTITY_COUNT.finditer(body))
            if len(matches) == 1:
                m = matches[0]
                canonical = _ENTITY_NORM.get(m.group("entity").casefold())
                val = _dec_count(m.group("num")) if canonical else None
                if canonical and val is not None:
                    by_entity.setdefault((canonical, scope), []).append(
                        {"page": page, "value": val, "quote": window(body, m)}
                    )
            n_matches = list(_SAMPLE_N.finditer(body))
            if len(n_matches) == 1:
                m = n_matches[0]
                val = _dec_count(m.group("num"))
                if val is not None:
                    by_entity.setdefault(("stichprobe (n)", scope), []).append(
                        {"page": page, "value": val, "quote": window(body, m)}
                    )
    conflicts: list[dict] = []
    for (entity, _scope), rows in sorted(by_entity.items()):
        distinct = []
        seen_vals: set[Decimal] = set()
        for row in rows:
            if row["value"] not in seen_vals:
                seen_vals.add(row["value"])
                distinct.append(row)
        if len(distinct) >= 2:
            first = min(distinct, key=lambda item: item["value"])
            second = max(distinct, key=lambda item: item["value"])
            diff = abs(first["value"] - second["value"])
            if diff <= Decimal("1"):
                continue
            conflicts.append(
                {
                    "entity": entity,
                    "first": first,
                    "second": second,
                    "difference": str(diff),
                }
            )
    return conflicts


def is_flattery_only(description: str, rationale: str) -> bool:
    """Reject hollow flattery without factual grounding (A3-28)."""
    desc = " ".join(description.strip().split())
    rat = " ".join(rationale.strip().split())
    if _FLATTERY_ONLY.match(desc) or _HOLLOW_PRAISE_PHRASES.match(desc):
        return True
    if _HOLLOW_PRAISE_PHRASES.match(rat):
        return True
    return False


def _context_quote_ok(ctx: S2Context, claim: dict, row: MetricContext) -> bool:
    anchor = ctx.verify(ZAHLEN_KONSISTENZ, claim["page"], row.context_quote)
    if not anchor or anchor.start > claim["start"] or anchor.end < claim["end"]:
        return False
    text = row.context_quote.casefold()
    return all(getattr(row, key).casefold() in text for key in CONTEXT_KEYS if getattr(row, key))


def _metric_difference(first: dict, second: dict) -> CalculationClaim | None:
    if first["unit"] != second["unit"]:
        return None
    return CalculationClaim(
        operation="difference",
        operands=[first["value"], second["value"]],
        claimed_value=str(Decimal(first["value"]) - Decimal(second["value"])),
        tolerance="0",
    )


async def zahlen_konsistenz(ctx: S2Context) -> tuple[list[S3RawFinding], dict]:
    report = numerical_consistency(ctx.document)
    claims = {c["id"]: c for c in report["claims"]}
    findings: list[S3RawFinding] = []
    seen: set[tuple[int, int]] = set()
    scope = {"method": "numerical_consistency+decimal", "pixels_interpreted": False}

    def add(
        kind_key,
        page,
        quote,
        description,
        rationale,
        supporting=(),
        extra=None,
        calculation: CalculationClaim | None = None,
    ):
        findings.append(
            ctx.finding(
                ZAHLEN_KONSISTENZ,
                "2.3",
                "CRITICISM",
                description,
                rationale,
                page,
                quote,
                supporting=list(supporting),
                calculation=calculation,
                extra={"check": kind_key, **(extra or {})},
                deterministic=kind_key != "metric_context_model",
            )
        )

    for row in report["arithmetic"]:
        if row["status"] != "ARITHMETIC_MISMATCH_CANDIDATE":
            continue
        seen.add((row["page"], row["start"]))
        computed_str = str(Decimal(row["calculated_percent"]).quantize(Decimal("0.01")))
        pair_m = _RATIO_PAIR.search(row["quote"])
        calc = (
            CalculationClaim(
                operation="ratio_percent",
                operands=[pair_m.group(1), pair_m.group(2)],
                claimed_value=computed_str,
                tolerance="0.05",
            )
            if pair_m
            else None
        )
        add(
            "ratio",
            row["page"],
            row["quote"],
            f"Prozentangabe passt nicht zur Rechnung: berichtet {row['reported_percent']} %, "
            f"berechnet {computed_str} %.",
            "Decimal-Nachrechnung mit Rundungstoleranz; eine andere Bezugsgröße ist möglich.",
            calculation=calc,
        )
    for issue in check_percentage_statements(ctx.document.pages):
        if any(p == issue["page"] and abs(s - issue["start"]) < 40 for p, s in seen):
            continue
        quote = ctx.document.pages[issue["page"]][issue["start"] : issue["end"]]
        seen.add((issue["page"], issue["start"]))
        pair_m = _RATIO_PAIR.search(quote)
        calc = (
            CalculationClaim(
                operation="ratio_percent",
                operands=[pair_m.group(1), pair_m.group(2)],
                claimed_value=issue["computed_percent"],
                tolerance="0.05",
            )
            if pair_m
            else None
        )
        add(
            "ratio",
            issue["page"],
            quote,
            f"Prozentangabe passt nicht zur Rechnung: berichtet {issue['stated_percent']} %, "
            f"berechnet {issue['computed_percent']} %.",
            "Decimal-Nachrechnung mit Rundungstoleranz; " + "; ".join(issue["alternatives"]),
            calculation=calc,
        )
    for issue in percent_sum_issues(ctx.document.pages):
        calc = (
            CalculationClaim(
                operation="sum_percent",
                operands=issue["parts"],
                claimed_value=issue["sum"],
                expected_total=issue["claimed_total"],
                tolerance=issue["tolerance"],
            )
            if len(issue.get("parts") or []) >= 2
            else None
        )
        add(
            "percent_sum",
            issue["page"],
            issue["quote"],
            f"Prozentanteile summieren sich auf {issue['sum']} % statt {issue['claimed_total']} %.",
            f"Decimal-Summe mit Rundungstoleranz ±{issue['tolerance']} Prozentpunkte.",
            calculation=calc,
        )
    for conflict in entity_count_conflicts(ctx.document.pages):
        first, second = conflict["first"], conflict["second"]
        ctx.add_edge(
            ZAHLEN_KONSISTENZ,
            "CONTRADICTS",
            first["page"],
            first["quote"],
            second["page"],
            second["quote"],
            label=f"entity_count:{conflict['entity']}",
        )
        add(
            "entity_count_conflict",
            first["page"],
            first["quote"],
            f"Zahlenwiderspruch bei {conflict['entity']}: "
            f"{first['value']} (Seite {first['page']}) vs. "
            f"{second['value']} (Seite {second['page']}).",
            "Deterministischer Decimal-Abgleich zweier Gesamtangaben derselben Bezugsgröße; "
            "eine abweichende Teilmenge oder Bereinigung prüft die Gutachter:in.",
            supporting=[{"page": second["page"], "quote": second["quote"]}],
            calculation=CalculationClaim(
                operation="difference",
                operands=[str(second["value"]), str(first["value"])],
                claimed_value=conflict["difference"],
                tolerance="0",
            ),
            extra={"entity": conflict["entity"], "difference": conflict["difference"]},
        )
    for comparison in report["comparisons"]:
        if comparison["status"] != "NUMERIC_CONFLICT_CANDIDATE":
            continue
        first, second = claims[comparison["first_id"]], claims[comparison["second_id"]]
        ctx.add_edge(
            ZAHLEN_KONSISTENZ,
            "CONTRADICTS",
            first["page"],
            first["quote"],
            second["page"],
            second["quote"],
            label=f"metric:{first['metric']}",
        )
        add(
            "metric_conflict",
            first["page"],
            first["quote"],
            f"Kennzahl {first['metric']} wird im identischen Kontext unterschiedlich berichtet "
            f"({first['value']} vs. {second['value']}).",
            "Kontext (Experiment, Modell, Datensatz, Split) im Text identisch angegeben.",
            calculation=_metric_difference(first, second),
            supporting=[{"page": second["page"], "quote": second["quote"]}],
        )

    # Model-assisted context only for same-metric mentions whose context the regex left open.
    open_claims = [c for c in claims.values() if not c["context_complete"]]
    by_metric: dict[str, list[dict]] = {}
    for claim in open_claims:
        by_metric.setdefault(f"{claim['metric']}|{claim['dimension']}", []).append(claim)
    candidates = [
        c
        for group in by_metric.values()
        if len({c["normalized"] for c in group}) > 1
        for c in group
    ][:12]
    model_used = False
    if len(candidates) >= 2:
        mentions = []
        for c in candidates:
            text = ctx.document.pages[c["page"]]
            mentions.append(
                {
                    "mention_id": c["id"],
                    "metric": c["metric"],
                    "page": c["page"],
                    "text": text[max(0, c["start"] - 220) : c["end"] + 120],
                }
            )
        while mentions:
            room = ctx.text_budget(SYSTEM_CONTEXT, {"mentions": []}, MetricContextBatch, 1024)
            if room >= json_bytes(mentions):
                break
            mentions = mentions[:-1]
        if len(mentions) >= 2:
            model_used = True
            batch = await ctx.ask(
                ZAHLEN_KONSISTENZ,
                SYSTEM_CONTEXT,
                {"mentions": mentions},
                MetricContextBatch,
                max_tokens=1024,
            )
            assigned = {}
            for row in batch.metric_contexts:
                claim = claims.get(row.mention_id)
                if claim is None or row.mention_id in assigned:
                    continue
                key = tuple(getattr(row, k).casefold().strip() for k in CONTEXT_KEYS)
                if not all(key[:4]) or not _context_quote_ok(ctx, claim, row):
                    continue
                assigned[row.mention_id] = key
            ids = list(assigned)
            for i, first_id in enumerate(ids):
                for second_id in ids[i + 1 :]:
                    first, second = claims[first_id], claims[second_id]
                    if (
                        assigned[first_id] != assigned[second_id]
                        or first["metric"] != second["metric"]
                        or first["dimension"] == "UNSPECIFIED"
                        or not first["extraction_verified"]
                        or not second["extraction_verified"]
                        or any(
                            first["context"].get(k) != second["context"].get(k)
                            or first["context"].get(k) == "AMBIGUOUS"
                            for k in ("run", "seed", "fold")
                        )
                        or first["dimension"] != second["dimension"]
                        or first["metric_variant"] != second["metric_variant"]
                        or first["uncertainty_present"]
                        or second["uncertainty_present"]
                    ):
                        continue
                    difference = abs(Decimal(first["normalized"]) - Decimal(second["normalized"]))
                    radius = Decimal(first["rounding_radius"]) + Decimal(second["rounding_radius"])
                    if difference <= radius:
                        continue
                    ctx.add_edge(
                        ZAHLEN_KONSISTENZ,
                        "CONTRADICTS",
                        first["page"],
                        first["quote"],
                        second["page"],
                        second["quote"],
                        label=f"metric_ctx:{first['metric']}",
                    )
                    add(
                        "metric_context_model",
                        first["page"],
                        first["quote"],
                        f"Kennzahl {first['metric']} wird für denselben Kontext "
                        f"({', '.join(v for v in assigned[first_id] if v)}) unterschiedlich "
                        f"berichtet ({first['value']} vs. {second['value']}).",
                        "Kontext vom Modell aus dem umgebenden Text zugeordnet und per Zitat "
                        "belegt; der Wertevergleich erfolgte in Python (Decimal).",
                        calculation=_metric_difference(first, second),
                        supporting=[{"page": second["page"], "quote": second["quote"]}],
                        extra={"uncertainty": "CONTEXT_ASSIGNED_BY_MODEL"},
                    )
    return findings, {
        "status": "COMPLETED",
        "coverage": {
            **scope,
            "metric_mentions": len(claims),
            "context_open": len(open_claims),
            "model_context_assignment": model_used,
        },
        "artifact": {
            "arithmetic_checked": len(report["arithmetic"]),
            "comparisons_checked": len(report["comparisons"]),
            "unparsed_candidates": len(report["unparsed_candidates"]),
            "findings": len(findings),
        },
    }


# ----------------------------------------------------------------------------- Stärken


async def staerken(ctx: S2Context) -> tuple[list[S3RawFinding], dict]:
    skeleton = {"research_core": ctx.research_core_view(), "pages": {}}
    budget = ctx.text_budget(SYSTEM_STRENGTHS, skeleton, StrengthList, ctx.max_output_tokens)
    excerpt = ctx.excerpt(
        ("einleitung", "grundlagen", "methodik", "ergebnisse", "fazit", "literatur"), budget
    )
    if not excerpt.located:
        return [], {"status": "NOT_RUN", "reason": "SECTIONS_NOT_LOCATED"}
    result = await ctx.ask(
        STAERKEN, SYSTEM_STRENGTHS, {**skeleton, "pages": excerpt.pages}, StrengthList
    )
    findings: list[S3RawFinding] = []
    per_block: dict[str, int] = {}
    rejected_flattery = 0
    seen = set()
    for strength in result.strengths:
        key = (strength.page, " ".join(strength.quote.casefold().split()), strength.criterion_id)
        if (
            key in seen
            or re.search(r"[.!?]\s+[A-ZÄÖÜ]", strength.description)
            or len(strength.description.split()) < 2
        ):
            continue
        seen.add(key)
        if (
            len(findings) >= MAX_STRENGTHS
            or strength.criterion_id not in ctx.catalog_criteria
            or strength.criterion_id not in S2_AGENT_SPECS[STAERKEN].criterion_ids
        ):
            continue
        if is_flattery_only(strength.description, strength.rationale):
            rejected_flattery += 1
            continue
        block = strength.criterion_id.split(".")[0]
        if per_block.get(block, 0) >= MAX_STRENGTHS_PER_BLOCK:
            continue
        if ctx.verify(STAERKEN, strength.page, strength.quote) is None:
            continue
        per_block[block] = per_block.get(block, 0) + 1
        findings.append(
            ctx.finding(
                STAERKEN,
                strength.criterion_id,
                "STRENGTH",
                strength.description,
                strength.rationale,
                strength.page,
                strength.quote,
                extra={"gate2_verifiable_claim": True},
            )
        )
    return findings, {
        "status": "COMPLETED",
        "coverage": excerpt.coverage(),
        "artifact": {
            "per_block": per_block,
            "cap": MAX_STRENGTHS,
            "rejected_flattery": rejected_flattery,
        },
    }
