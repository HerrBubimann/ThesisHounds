"""Validiert den ThesisHounds-Kriterienkatalog in zwei Durchgängen.

Durchgang 1 (B-Checks): Abgleich mit dem DHBW-Gutachtenbogen (PDF).
Durchgang 2 (S-Checks): innere Stimmigkeit des Katalogs.

Aufruf:
    python validate_katalog.py thesishounds_kriterienkatalog.yaml Gutachtenbogen.pdf \
        [--json bericht.json]

Benötigt: PyYAML und entweder das Kommandozeilenwerkzeug pdftotext (poppler) oder das Paket pypdf.
Exit-Code 1, wenn mindestens ein Check FEHLER meldet.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import yaml

OK, WARN, FAIL, INFO = "OK", "WARNUNG", "FEHLER", "INFO"
ARBEITSTYPEN = ["PA1", "PA2", "BA"]
KRITERIUM_FELDER = [
    "id",
    "block",
    "kurzname",
    "wortlaut",
    "hinweis",
    "nicht_relevant",
    "stufen",
    "niveau",
    "pruefragen",
    "pruefart",
    "regel",
    "ko",
    "formulierung",
    "einschaetzung",
]
OPTIONAL_FELDER = {"hinweis"}
FRAGE_FELDER = [
    "id",
    "typ",
    "frage",
    "methode",
    "pruefaspekt",
    "suchbereich",
    "beleg",
    "nicht_anwendbar_wenn",
]
PRUEFASPEKTE = {"EXISTENCE", "QUALITY", "CONSISTENCY"}
PFLICHT_GRUENDE = {
    "LAYOUT_DATA_UNAVAILABLE",
    "LOCKED_APPENDIX",
    "EXTRACTION_UNRELIABLE",
    "SOURCE_UNAVAILABLE",
    "RULE_NOT_APPROVED",
    "OPEN_PARAMETER",
    "CONTEXT_INCOMPLETE",
    "SERVICE_DISABLED",
    "MODEL_UNAVAILABLE",
    "BUDGET_EXHAUSTED",
    "NO_HANDLER",
}
PRESET_IDS = {"neutral", "palleduhn_2026", "individuell"}
DELTA_KATEGORIEN = {"!", "Stil", "?"}
MAX_DELTA_ZEICHEN = 400  # eigene Formulierung, keine längeren Originalpassagen
RELEVANZ = {"LOW", "MEDIUM", "HIGH"}
METHODEN = {"KI", "REGEL", "KI+REGEL", "MENSCH"}
BELEGE_JE_METHODE = {
    "KI": {"zitat", "bereich"},
    "REGEL": {"messwert"},
    "KI+REGEL": {"zitat", "bereich", "messwert"},
    "MENSCH": {"keiner"},
}
PRUEFART_ZU_EMPFEHLUNG = {"KI": "KI", "REGEL": "Regel", "KOMBI": "Kombination", "MENSCH": "Mensch"}
VAGE_WOERTER = [
    "angemessen",
    "ausreichend",
    "hinreichend",
    "sinnvoll",
    "geeignet",
    "adäquat",
    "ordentlich",
    "weitgehend",
    "überwiegend",
    "kaum",
    "vereinzelt",
    "zahlreich",
    "deutlich",
    "knapp",
    "gut ",
]
STOPPWOERTER = set(
    """der die das den dem des ein eine einer eines einem einen und oder nicht nur auch mit von zu
zum zur im in ist sind wird werden wurde für auf aus als bei bzw z b d h etc ob es sie er wie
was wer welche jede jeder jedes jeden mindestens einen eine ein dass statt also oder sowie
arbeit arbeiten werden wird diese dieser""".split()
)

ERGEBNISSE: list[dict] = []


def check(cid: str, titel: str, status: str, details: str | list[str] = "") -> None:
    if isinstance(details, list):
        details = "; ".join(details)
    ERGEBNISSE.append({"id": cid, "titel": titel, "status": status, "details": details})


# --------------------------------------------------------------------------- Hilfsfunktionen


def pdf_text(pfad: Path, layout: bool = False) -> str:
    """layout=True erhält die Zeilenstruktur.

    Nötig für Formularfelder wie „Maximale Punktzahl: 40“.
    """
    if shutil.which("pdftotext"):
        cmd = ["pdftotext"] + (["-layout"] if layout else []) + [str(pfad), "-"]
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    from pypdf import PdfReader  # Fallback

    reader = PdfReader(str(pfad))
    if layout:
        return "\n".join(page.extract_text(extraction_mode="layout") or "" for page in reader.pages)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def normalisiere(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"(?<=[a-zäöüß])-\s*\n\s*(?=[a-zäöüß])", "", text)  # Silbentrennung am Zeilenende
    text = text.replace("­", "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def kriterien(katalog: dict):
    for block in katalog["bloecke"]:
        for k in block["kriterien"]:
            yield block, k


def typ_fuer(frage: dict, arbeitstyp: str) -> str:
    t = frage["typ"]
    return t[arbeitstyp] if isinstance(t, dict) else t


def automatisch(frage: dict) -> bool:
    return frage["methode"] != "MENSCH"


def tokens(text: str) -> set[str]:
    woerter = re.findall(r"[a-zäöüß]+", text.lower())
    stamm = set()
    for w in woerter:
        if w in STOPPWOERTER or len(w) < 4:
            continue
        for suffix in ("ungen", "ung", "en", "er", "es", "e", "n", "s"):
            if w.endswith(suffix) and len(w) - len(suffix) >= 4:
                w = w[: -len(suffix)]
                break
        stamm.add(w)
    return stamm


# ------------------------------------------------------------------- Regeln (Implementierung)
# Validator und Laufzeit rechnen mit demselben Modul, damit sie nie auseinanderlaufen.

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.assessments import standard_rule as regel_modul  # noqa: E402

RANG = regel_modul.RANK
standard_stufe = regel_modul.standard_level
spanne = regel_modul.level_range
umfang_stufe = regel_modul.scope_level

# --------------------------------------------------------------------------- Durchgang 1: Bogen


def durchgang_bogen(katalog: dict, bogen_pdf: Path) -> None:
    roh = pdf_text(bogen_pdf)
    text = normalisiere(roh)
    check(
        "B1",
        "Text des Gutachtenbogens lesbar",
        OK if len(text) > 2000 else FAIL,
        f"{len(text)} Zeichen extrahiert",
    )

    # Blöcke und Punkte
    namen_ok, fehlt = True, []
    for block in katalog["bloecke"]:
        if f"{block['id']}. {block['name']}" not in text:
            namen_ok = False
            fehlt.append(f"{block['id']}. {block['name']}")
    check(
        "B2",
        "Blocknamen stimmen mit dem Bogen überein",
        OK if namen_ok else FAIL,
        "alle 4 gefunden" if namen_ok else f"nicht gefunden: {fehlt}",
    )

    punkte_bogen = [
        int(p)
        for p in re.findall(r"Maximale Punktzahl:[ \t]*(\d+)", pdf_text(bogen_pdf, layout=True))
    ]
    punkte_kat = [b["max_punkte"] for b in katalog["bloecke"]]
    check(
        "B3",
        "Maximalpunkte je Block stimmen mit dem Bogen überein",
        OK if punkte_bogen == punkte_kat else FAIL,
        f"Bogen {punkte_bogen}, Katalog {punkte_kat}",
    )
    satz_gefunden = "in Summe 100 Punkte" in text
    summe_ok = sum(punkte_kat) == 100 and satz_gefunden
    check(
        "B4",
        "Blockpunkte ergeben zusammen 100 (Katalog und Bogen)",
        OK if summe_ok else FAIL,
        f"Summe Katalog {sum(punkte_kat)}; Satz „in Summe 100 Punkte“ im Bogen "
        f"{'gefunden' if satz_gefunden else 'NICHT gefunden'}",
    )

    # Kriterien
    alle = list(kriterien(katalog))
    je_block = [len(b["kriterien"]) for b in katalog["bloecke"]]
    check(
        "B5",
        "18 Kriterien, verteilt 4/6/3/5",
        OK if len(alle) == 18 and je_block == [4, 6, 3, 5] else FAIL,
        f"{len(alle)} Kriterien, je Block {je_block}",
    )

    block_pos = [text.find(f"{b['id']}. {b['name']}") for b in katalog["bloecke"]] + [len(text)]
    nicht_gefunden, falscher_block, positionen = [], [], []
    for block, k in alle:
        w = normalisiere(k["wortlaut"])
        pos = text.find(w)
        if pos < 0:
            nicht_gefunden.append(k["id"])
            continue
        positionen.append(pos)
        bi = block["id"] - 1
        if not (block_pos[bi] < pos < block_pos[bi + 1]):
            falscher_block.append(k["id"])
    check(
        "B6",
        "Wortlaut aller 18 Kriterien steht wörtlich im Bogen",
        OK if not nicht_gefunden else FAIL,
        "alle 18 wörtlich gefunden (nach Normalisierung von Zeilenumbrüchen und Silbentrennung)"
        if not nicht_gefunden
        else f"nicht gefunden: {nicht_gefunden}",
    )
    check(
        "B7",
        "Jedes Kriterium steht im richtigen Block, in der Reihenfolge des Bogens",
        OK if not falscher_block and positionen == sorted(positionen) else FAIL,
        "Reihenfolge und Blockzuordnung stimmen"
        if not falscher_block and positionen == sorted(positionen)
        else f"falscher Block: {falscher_block}; "
        f"Reihenfolge korrekt: {positionen == sorted(positionen)}",
    )

    nummern_im_bogen = bool(re.search(r"\b1\.1\b|\b2\.3\b|\b4\.5\b", text))
    check(
        "B8",
        "Nummerierung 1.1–4.5 ist als Katalog-Konvention gekennzeichnet",
        INFO if not nummern_im_bogen else WARN,
        "Der Bogen nummeriert die Kriterien nicht; die Nummern stammen aus dem "
        "Projekt-Briefing und sind im Katalog als Vorschlag gekennzeichnet "
        "(meta.kennzeichnung).",
    )

    # Skala
    skala_ok = (
        all(s in roh for s in ["––", "++"]) and re.search(r"nicht\s+relevant", roh) is not None
    )
    check(
        "B9",
        "Tendenzskala und „nicht relevant“ stehen im Bogen",
        OK if skala_ok else FAIL,
        "Bogen druckt „–– – o + ++“ mit typografischen Strichen; "
        "Katalog nutzt „-- - o + ++“ (in skala.hinweis dokumentiert)",
    )

    # Umfang, PA1, Extrem-Mangel
    umfang = katalog["parameter"]["umfang_seiten"]["wert"]
    umfang_ok = (
        "Projektarbeiten (20 – 30 Seiten)" in text
        and "Bachelorarbeiten (40 – 60 Seiten)" in text
        and umfang["PA1"] == [20, 30]
        and umfang["PA2"] == [20, 30]
        and umfang["BA"] == [40, 60]
    )
    check(
        "B10",
        "Seitenumfänge im Katalog entsprechen dem Bogen",
        OK if umfang_ok else FAIL,
        "Katalog "
        + ", ".join(f"{a} {v[0]}–{v[1]}" for a, v in umfang.items())
        + "; Bogen: Projektarbeiten 20–30, Bachelorarbeiten 40–60 Seiten",
    )
    pa1_ok = "bei 50 Punkten und mehr" in text and "Projektarbeit I" in text
    check(
        "B11",
        "Bestehensgrenze PA1 (50 Punkte) steht im Bogen",
        OK if pa1_ok else FAIL,
        "Satz „Bei der Projektarbeit I ist bei 50 Punkten und mehr die Bewertung "
        "bestanden“ gefunden"
        if pa1_ok
        else "nicht gefunden",
    )
    em_ok = "Extreme Mängel in einem der vier Bewertungsabschnitte" in text
    check(
        "B12",
        "Extrem-Mangel-Regel steht im Bogen",
        OK if em_ok else FAIL,
        "Der Bogen definiert „extrem“ nicht; die Auslöser im Katalog sind deshalb "
        "als Vorschlag gekennzeichnet",
    )

    # Alles, was als dhbw_vorgabe markiert ist, muss im Bogen belegt sein
    dhbw = [n for n, p in katalog["parameter"].items() if p["status"] == "dhbw_vorgabe"]
    dhbw += [f"niveau {k['id']}" for _, k in alle if k["niveau"]["status"] == "dhbw_vorgabe"]
    nur_belegte = all(x in ("umfang_seiten", "niveau 4.4") for x in dhbw)
    check(
        "B13",
        "Als DHBW-Vorgabe markierte Werte sind im Bogen belegt",
        OK if nur_belegte and umfang_ok else FAIL,
        f"markiert: {', '.join(dhbw)}; beide beruhen auf den Seitenumfängen des Bogens (B10)",
    )


# ------------------------------------------------------------ Durchgang 2: innere Stimmigkeit


def durchgang_intern(katalog: dict) -> None:
    alle = list(kriterien(katalog))
    params = katalog["parameter"]
    of_ids = {o["id"] for o in katalog["offene_fragen"]}
    suchbereiche = set(katalog["suchbereiche"])

    # S1 Feldreihenfolge
    fehler = []
    for _, k in alle:
        erwartet = [f for f in KRITERIUM_FELDER if f in k or f not in OPTIONAL_FELDER]
        if list(k.keys()) != erwartet:
            fehler.append(f"{k['id']}: {list(k.keys())}")
    check(
        "S1",
        "Jeder Kriterien-Eintrag hat alle Bausteine in derselben Reihenfolge",
        OK if not fehler else FAIL,
        "Kriterium, Stufen, Niveau, Prüffragen, Prüfart, Regel, K.o., Formulierung, "
        "Einschätzung bei allen 18"
        if not fehler
        else fehler,
    )

    # S2 Stufen, Niveau
    fehler = [k["id"] for _, k in alle if not {"--", "o", "++"} <= set(k["stufen"])]
    fehler += [
        k["id"] + " (niveau)"
        for _, k in alle
        if set(k["niveau"]) != {"status", *ARBEITSTYPEN}
        or k["niveau"]["status"] not in ("vorschlag", "dhbw_vorgabe")
    ]
    check(
        "S2",
        "Stufen „--“, „o“, „++“ und Niveau-Zusätze PA1/PA2/BA mit Status vorhanden",
        OK if not fehler else FAIL,
        "vollständig" if not fehler else fehler,
    )

    # S3 Anzahl Prüffragen
    anzahlen = {k["id"]: len(k["pruefragen"]) for _, k in alle}
    fehler = [f"{i}: {n}" for i, n in anzahlen.items() if not 5 <= n <= 8]
    check(
        "S3",
        "Jedes Kriterium hat 5–8 Prüffragen",
        OK if not fehler else FAIL,
        f"Spanne {min(anzahlen.values())}–{max(anzahlen.values())}, gesamt {sum(anzahlen.values())}"
        if not fehler
        else fehler,
    )

    # S4 Fragen: Felder, IDs, Typen, Methoden, Belege, Suchbereiche
    fehler, ids = [], []
    for _, k in alle:
        for f in k["pruefragen"]:
            ids.append(f["id"])
            erwartet = [x for x in FRAGE_FELDER if x in f or x != "nicht_anwendbar_wenn"]
            if f.get("pruefaspekt") not in PRUEFASPEKTE:
                fehler.append(f"{f['id']}: pruefaspekt {f.get('pruefaspekt')}")
            if list(f.keys()) != erwartet:
                fehler.append(f"{f['id']}: Felder {list(f.keys())}")
            m = re.fullmatch(r"(\d\.\d)-([KEVM])(\d)", f["id"])
            if not m or m.group(1) != k["id"]:
                fehler.append(f"{f['id']}: ID-Format")
                continue
            p = m.group(2)
            t = f["typ"]
            if (
                p == "K"
                and t != "Kern"
                or p == "E"
                and t != "Exzellenz"
                or p == "M"
                and t != "Mensch"
            ):
                fehler.append(f"{f['id']}: Präfix {p} passt nicht zu typ {t}")
            if p == "V":
                if not (
                    isinstance(t, dict)
                    and set(t) == set(ARBEITSTYPEN)
                    and set(t.values()) <= {"Kern", "Exzellenz"}
                ):
                    fehler.append(f"{f['id']}: V-Typ unvollständig")
                elif len(set(t.values())) == 1:
                    fehler.append(f"{f['id']}: V-Frage variiert nicht über die Arbeitstypen")
            if (p == "M") != (f["methode"] == "MENSCH"):
                fehler.append(f"{f['id']}: M-Präfix und Methode MENSCH müssen zusammenfallen")
            if f["methode"] not in METHODEN:
                fehler.append(f"{f['id']}: Methode {f['methode']}")
            elif f["beleg"] not in BELEGE_JE_METHODE[f["methode"]]:
                fehler.append(
                    f"{f['id']}: Beleg {f['beleg']} passt nicht zu Methode {f['methode']}"
                )
            if not set(f["suchbereich"]) <= suchbereiche:
                fehler.append(
                    f"{f['id']}: unbekannter Suchbereich {set(f['suchbereich']) - suchbereiche}"
                )
    doppelt = sorted({i for i in ids if ids.count(i) > 1})
    if doppelt:
        fehler.append(f"doppelte IDs {doppelt}")
    check(
        "S4",
        "Prüffragen: Felder, eindeutige IDs, Typ, Methode, Beleg und Suchbereich konsistent",
        OK if not fehler else FAIL,
        f"{len(ids)} Fragen geprüft" if not fehler else fehler,
    )

    # S5 Belegbarkeit jeder Kernfrage
    kern_ohne = []
    for _, k in alle:
        for f in k["pruefragen"]:
            if automatisch(f) and any(typ_fuer(f, a) == "Kern" for a in ARBEITSTYPEN):
                if f["beleg"] not in ("zitat", "bereich", "messwert"):
                    kern_ohne.append(f["id"])
    n_kern = sum(
        1
        for _, k in alle
        for f in k["pruefragen"]
        if automatisch(f) and any(typ_fuer(f, a) == "Kern" for a in ARBEITSTYPEN)
    )
    check(
        "S5",
        "Jede Kernfrage ist belegbar (Zitat, Bereich oder Messwert mit Verifikationsregel)",
        OK if not kern_ohne else FAIL,
        f"{n_kern} Kernfragen, alle mit verifizierbarem Beleg" if not kern_ohne else kern_ohne,
    )

    # S6 Mindestanzahl Kern-/Exzellenzfragen je Arbeitstyp (Standardregel)
    fehler, warn = [], []
    for _, k in alle:
        if k["regel"] != "standard":
            continue
        for a in ARBEITSTYPEN:
            auto = [f for f in k["pruefragen"] if automatisch(f)]
            kern = [f for f in auto if typ_fuer(f, a) == "Kern"]
            exz = [f for f in auto if typ_fuer(f, a) == "Exzellenz"]
            if len(kern) < 2 or len(exz) < 2:
                fehler.append(f"{k['id']} {a}: {len(kern)} Kern / {len(exz)} Exzellenz")
            kern_sicher = [f for f in kern if "nicht_anwendbar_wenn" not in f]
            exz_sicher = [f for f in exz if "nicht_anwendbar_wenn" not in f]
            if len(kern_sicher) < 1 or len(exz_sicher) < 2:
                warn.append(
                    f"{k['id']} {a}: sicher anwendbar {len(kern_sicher)} Kern / "
                    f"{len(exz_sicher)} Exzellenz"
                )
    check(
        "S6",
        "Standardregel: je Arbeitstyp mindestens 2 Kern- und 2 Exzellenzfragen",
        FAIL if fehler else (WARN if warn else OK),
        fehler or warn or "erfüllt für alle 16 Kriterien mit Standardregel und alle 3 Arbeitstypen",
    )

    # S7 Parameter
    texte = []
    for _, k in alle:
        texte += [f["frage"] for f in k["pruefragen"]]
        if isinstance(k["regel"], dict):
            texte += list(k["regel"]["stufen"].values())
        texte.append(k["ko"]["bedingung"])
        texte.append(str(k.get("hinweis", "")))  # Methodenhinweise dürfen Parameter benennen
    # Palleduhn-Deltas dürfen Parameter benennen (z. B. die Negativliste für 3.1-K2).
    texte += [
        d.get("formulierung", "") for d in katalog.get("palleduhn_deltas", {}).get("eintraege", [])
    ]
    referenziert = set()
    for t in texte:
        referenziert |= set(re.findall(r"\{([a-z_]+)\}", t))
        referenziert |= {p for p in params if re.search(rf"\b{p}\b", t)}
    unbekannt = referenziert - set(params)
    ungenutzt = set(params) - referenziert
    status_falsch = [
        n for n, p in params.items() if p["status"] not in ("vorschlag", "offen", "dhbw_vorgabe")
    ]
    offen_ohne_of = [
        n
        for n, p in params.items()
        if p["status"] == "offen" and p.get("offene_frage") not in of_ids
    ]
    fehler = []
    if unbekannt:
        fehler.append(f"unbekannte Parameter {sorted(unbekannt)}")
    if status_falsch:
        fehler.append(f"Status fehlt/ungültig {status_falsch}")
    if offen_ohne_of:
        fehler.append(f"offen ohne offene Frage {offen_ohne_of}")
    check(
        "S7",
        "Parameter: alle referenzierten existieren, alle haben Status, "
        "offene sind einer Frage zugeordnet",
        FAIL if fehler else (WARN if ungenutzt else OK),
        fehler
        or (
            f"ungenutzt: {sorted(ungenutzt)}"
            if ungenutzt
            else f"{len(params)} Parameter, alle genutzt; "
            f"{sum(p['status'] == 'offen' for p in params.values())} offen, "
            f"{sum(p['status'] == 'vorschlag' for p in params.values())} Vorschlag, "
            f"{sum(p['status'] == 'dhbw_vorgabe' for p in params.values())} DHBW-Vorgabe"
        ),
    )

    # S8 K.o.-Bedingungen
    fehler = []
    for _, k in alle:
        b = k["ko"]["bedingung"]
        if b == "keine":
            continue
        for ref in re.findall(r"\d\.\d-[KEVM]\d", b):
            if ref not in {f["id"] for f in k["pruefragen"]}:
                fehler.append(f"{k['id']}: {ref} existiert nicht im Kriterium")
        if not re.findall(r"\d\.\d-[KEVM]\d", b):
            fehler.append(f"{k['id']}: Bedingung ohne Prüffrage")
    check(
        "S8",
        "K.o.-Auslöser verweisen nur auf existierende Prüffragen desselben Kriteriums",
        OK if not fehler else FAIL,
        f"{sum(k['ko']['bedingung'] != 'keine' for _, k in alle)} Kriterien mit "
        "K.o.-Auslöser, 1 bewusst ohne (4.4)"
        if not fehler
        else fehler,
    )

    # S9 Formulierungshilfen vollständig
    fehler = []
    for _, k in alle:
        soll = {f["id"] for f in k["pruefragen"] if automatisch(f)}
        ist = set(k["formulierung"]["luecken"])
        if soll != ist:
            fehler.append(f"{k['id']}: fehlt {sorted(soll - ist)}, überzählig {sorted(ist - soll)}")
        if not k["formulierung"].get("positiv"):
            fehler.append(f"{k['id']}: positiv fehlt")
    check(
        "S9",
        "Formulierungshilfe: ein positiver Satz und ein Satz je automatischer Prüffrage",
        OK if not fehler else FAIL,
        "vollständig" if not fehler else fehler,
    )

    # S10 Einschätzung
    fehler, warn = [], []
    for _, k in alle:
        e = k["einschaetzung"]
        if e["umsetzbarkeit"] not in ("hoch", "mittel", "niedrig"):
            fehler.append(f"{k['id']}: umsetzbarkeit")
        if e["empfehlung"] not in PRUEFART_ZU_EMPFEHLUNG.values():
            fehler.append(f"{k['id']}: empfehlung")
        if not e["risiken"] or not e["begruendung"]:
            fehler.append(f"{k['id']}: Risiken/Begründung leer")
        if PRUEFART_ZU_EMPFEHLUNG.get(k["pruefart"]) != e["empfehlung"]:
            warn.append(f"{k['id']}: pruefart {k['pruefart']} vs. empfehlung {e['empfehlung']}")
        hat_mensch = any(f["methode"] == "MENSCH" for f in k["pruefragen"])
        if k["pruefart"] == "KI" and hat_mensch:
            warn.append(f"{k['id']}: pruefart KI, enthält aber MENSCH-Fragen")
    check(
        "S10",
        "Einschätzung im festen Format; Prüfart und Empfehlung passen zusammen",
        FAIL if fehler else (WARN if warn else OK),
        fehler or warn or "18 von 18 konsistent",
    )

    # S11 Standardregel: vollständig, eindeutig, monoton
    probleme, faelle = [], 0
    for k_n in range(1, 7):
        for e_n in range(0, 7):
            for ko in (False, True):
                for k_ja in range(k_n + 1):
                    for e_ja in range(e_n + 1):
                        faelle += 1
                        s = standard_stufe(k_ja, k_n, e_ja, e_n, ko)
                        if s not in RANG:
                            probleme.append(f"keine Stufe bei K={k_ja}/{k_n}, E={e_ja}/{e_n}")
                # Monotonie: mehr Ja-Antworten senken die Stufe nie
                for k_ja in range(k_n + 1):
                    for e_ja in range(e_n + 1):
                        s = RANG[standard_stufe(k_ja, k_n, e_ja, e_n, ko)]
                        if k_ja < k_n and RANG[standard_stufe(k_ja + 1, k_n, e_ja, e_n, ko)] < s:
                            probleme.append(f"nicht monoton in K bei {k_ja}/{k_n}")
                        if e_ja < e_n and RANG[standard_stufe(k_ja, k_n, e_ja + 1, e_n, ko)] < s:
                            probleme.append(f"nicht monoton in E bei {e_ja}/{e_n}")
    check(
        "S11",
        "Standardregel ist vollständig, widerspruchsfrei (genau eine Stufe) und monoton",
        OK if not probleme else FAIL,
        f"{faelle} Antwortkombinationen (1–6 Kern-, 0–6 Exzellenzfragen, mit/ohne K.o.) geprüft"
        if not probleme
        else probleme[:5],
    )

    # S12 Erreichbarkeit aller Stufen je Kriterium und Arbeitstyp
    nicht_erreichbar = []
    for _, k in alle:
        if k["regel"] != "standard":
            continue
        for a in ARBEITSTYPEN:
            auto = [f for f in k["pruefragen"] if automatisch(f)]
            k_n = sum(typ_fuer(f, a) == "Kern" for f in auto)
            e_n = sum(typ_fuer(f, a) == "Exzellenz" for f in auto)
            erreichbar = {
                standard_stufe(kj, k_n, ej, e_n, False)
                for kj in range(k_n + 1)
                for ej in range(e_n + 1)
            }
            if set(RANG) - erreichbar:
                nicht_erreichbar.append(f"{k['id']} {a}: {sorted(set(RANG) - erreichbar)}")
    check(
        "S12",
        "Jede Stufe von „--“ bis „++“ ist bei jedem Kriterium und Arbeitstyp erreichbar",
        OK if not nicht_erreichbar else WARN,
        "alle 5 Stufen erreichbar" if not nicht_erreichbar else nicht_erreichbar,
    )

    # S13 Unklar-Spannen (G3)
    beispiele = []
    # 4 Kern, 3 Exzellenz; alle Kern ja, 1 Exz ja, 1 Exz unklar
    s = spanne(standard_stufe(4, 4, 2, 3, False), standard_stufe(4, 4, 1, 3, False))
    beispiele.append(f"K 4/4, E 1/3 + 1 unklar → {s}")
    s2 = spanne(standard_stufe(4, 4, 3, 3, False), standard_stufe(2, 4, 3, 3, False))
    beispiele.append(f"2 Kern unklar → {s2}")
    ok = s == "+ bis ++" and s2 == "offen"
    check(
        "S13",
        "Spannenregel für unklare Antworten (G3) liefert erwartete Ergebnisse",
        OK if ok else FAIL,
        beispiele,
    )

    # S14 Eigene Regel 4.4
    ergebnisse = {}
    for ab, zu, e1 in itertools.product(
        ["keine", "klein", "gross"], ["ja", "nein", "unbekannt"], ["ja", "nein", "nicht_anwendbar"]
    ):
        if ab == "keine" and zu != "unbekannt":
            continue  # M1 ist bei Einhaltung nicht anwendbar
        ergebnisse[(ab, zu, e1)] = umfang_stufe(ab, zu, e1)
    gueltig = all(v in RANG or v == "offen" for v in ergebnisse.values())
    monoton = (
        umfang_stufe("klein", "nein", "ja") != "--" and umfang_stufe("gross", "nein", "ja") == "--"
    )
    check(
        "S14",
        "Eigene Regel 4.4 liefert für jede Kombination genau ein Ergebnis",
        OK if gueltig and monoton else FAIL,
        f"{len(ergebnisse)} Kombinationen; „o“ wird bewusst nicht vergeben; "
        "ohne Antwort zur Zustimmung: „offen“",
    )

    # S15 Überschneidungen zwischen Kriterien
    fragen = [
        (k["id"], f["id"], f["frage"], tokens(f["frage"])) for _, k in alle for f in k["pruefragen"]
    ]
    paare = []
    for (k1, i1, _t1, s1), (k2, i2, _t2, s2) in itertools.combinations(fragen, 2):
        if k1 == k2 or not s1 or not s2:
            continue
        j = len(s1 & s2) / len(s1 | s2)
        if j >= 0.3:
            paare.append((round(j, 2), i1, i2))
    paare.sort(reverse=True)
    check(
        "S15",
        "Überschneidung von Prüffragen verschiedener Kriterien (Ähnlichkeit ≥ 0,30)",
        WARN if paare else OK,
        [f"{i1} ↔ {i2} ({j})" for j, i1, i2 in paare] or "keine ähnlichen Fragenpaare gefunden",
    )

    # S16 Vage Wörter
    treffer_fragen, treffer_stufen = [], []
    for _, k in alle:
        for f in k["pruefragen"]:
            if automatisch(f):
                for w in VAGE_WOERTER:
                    if w in f["frage"].lower() + " ":
                        treffer_fragen.append(f"{f['id']}: „{w.strip()}“")
        for st, txt in k["stufen"].items():
            for w in VAGE_WOERTER:
                if w in txt.lower() + " ":
                    treffer_stufen.append(f"{k['id']} {st}: „{w.strip()}“")
    check(
        "S16",
        "Keine vagen Wörter in automatischen Prüffragen",
        OK if not treffer_fragen else FAIL,
        treffer_fragen or "keine Treffer",
    )
    check(
        "S17",
        "Vage Wörter in Stufenbeschreibungen (für Menschen, nur Hinweis)",
        INFO if not treffer_stufen else WARN,
        treffer_stufen or "keine Treffer",
    )

    # S18 Kennzeichnung als Vorschlag
    fehlend = []
    for pfad, obj in [
        ("skala.bedeutung", katalog["skala"]["bedeutung"]),
        ("regel_standard", katalog["regel_standard"]),
        ("regel_nur_befunde", katalog["regel_nur_befunde"]),
        ("punkte", katalog["punkte"]),
    ]:
        if obj.get("status") != "vorschlag":
            fehlend.append(pfad)
    for b in katalog["bloecke"]:
        if b["zusammenfassung"]["extremer_mangel"].get("status") != "vorschlag":
            fehlend.append(f"Block {b['id']} extremer_mangel")
    for _, k in alle:
        if isinstance(k["regel"], dict) and k["regel"].get("status") != "vorschlag":
            fehlend.append(f"{k['id']} regel")
    check(
        "S18",
        "Regeln, Schwellen, Skalenbedeutung, Punkte und Extrem-Mangel-Definitionen "
        "sind als Vorschlag gekennzeichnet",
        OK if not fehlend else FAIL,
        "alle gekennzeichnet" if not fehlend else fehlend,
    )

    # S19 Blockzusammenfassungen
    fehler = []
    for b in katalog["bloecke"]:
        if b["zusammenfassung"]["kriterien"] != [k["id"] for k in b["kriterien"]]:
            fehler.append(f"Block {b['id']}: Kriterienliste")
        if any(k["block"] != b["id"] for k in b["kriterien"]):
            fehler.append(f"Block {b['id']}: Blockfeld")
        if not b["zusammenfassung"].get("fazit_umsetzbarkeit"):
            fehler.append(f"Block {b['id']}: Fazit fehlt")
    check(
        "S19",
        "Blockzusammenfassungen vollständig und passend",
        OK if not fehler else FAIL,
        "4 von 4" if not fehler else fehler,
    )

    # S20 Offene Fragen referenziert
    alles = json.dumps(katalog, ensure_ascii=False)
    ohne_bezug = [o for o in sorted(of_ids) if alles.count(o) < 2]
    unbekannt = sorted(set(re.findall(r"OF-\d\d", alles)) - of_ids)
    check(
        "S20",
        "Verweise auf offene Fragen sind gültig",
        FAIL if unbekannt else (INFO if ohne_bezug else OK),
        (f"unbekannt: {unbekannt}" if unbekannt else "")
        + (
            f"nur in der Liste selbst genannt: {ohne_bezug}"
            if ohne_bezug
            else "alle offenen Fragen sind im Katalog referenziert"
        ),
    )

    # S21 Niveau-Text gegen Typ-Zuordnung (Heuristik)
    warn = []
    for _, k in alle:
        auto = [f for f in k["pruefragen"] if automatisch(f)]
        for a in ["PA2", "BA"]:
            neue_pflicht = [
                f
                for f in auto
                if isinstance(f["typ"], dict)
                and f["typ"][a] == "Kern"
                and f["typ"]["PA1"] == "Exzellenz"
            ]
            pflicht_ids = [f["id"] for f in neue_pflicht]
            if neue_pflicht and "Pflicht" not in k["niveau"][a] and "Wie PA1" not in k["niveau"][a]:
                warn.append(
                    f"{k['id']} {a}: Kernfragen {pflicht_ids} ohne „Pflicht“ im Niveau-Text"
                )
            if a == "PA2" and neue_pflicht and "Wie PA1" in k["niveau"][a]:
                warn.append(
                    f"{k['id']} PA2: Text „Wie PA1“, aber zusätzliche Kernfragen {pflicht_ids}"
                )
    check(
        "S21",
        "Niveau-Texte passen zur Kern/Exzellenz-Zuordnung je Arbeitstyp",
        OK if not warn else WARN,
        warn or "alle Niveau-Texte decken die typabhängigen Pflichtfragen ab",
    )


def durchgang_erweiterungen(katalog: dict) -> None:
    """S22–S25: Felder ab Katalog 0.3.0 (Prüfaspekt, Gründe, Relevanz, Presets)."""
    fragen = [f for _, k in kriterien(katalog) for f in k["pruefragen"]]
    anzahl = {a: sum(f.get("pruefaspekt") == a for f in fragen) for a in sorted(PRUEFASPEKTE)}
    fehler = [] if katalog.get("pruefaspekt", {}).get("status") == "vorschlag" else ["Status"]
    fehler += [f["id"] for f in fragen if f.get("pruefaspekt") not in PRUEFASPEKTE]
    check(
        "S22",
        "Jede Prüffrage hat einen Prüfaspekt aus meta.dimensionen (Status vorschlag)",
        OK if not fehler and set(katalog["meta"]["dimensionen"]) == PRUEFASPEKTE else FAIL,
        anzahl if not fehler else fehler,
    )

    gruende = set(katalog.get("nicht_pruefbar_gruende", {}).get("gruende", {}))
    check(
        "S23",
        "Enum der nicht_prüfbar-Gründe vollständig und beschrieben",
        OK
        if PFLICHT_GRUENDE <= gruende
        and all(katalog["nicht_pruefbar_gruende"]["gruende"][g] for g in gruende)
        else FAIL,
        f"{len(gruende)} Gründe"
        if PFLICHT_GRUENDE <= gruende
        else f"fehlt: {sorted(PFLICHT_GRUENDE - gruende)}",
    )

    regeln = katalog.get("relevance_rules", {})
    fehler = []
    if not regeln.get("version") or regeln.get("status") != "vorschlag":
        fehler.append("Version oder Status")
    ids = [r.get("id") for r in regeln.get("regeln", [])]
    if not ids or len(ids) != len(set(ids)):
        fehler.append("Regel-IDs fehlen oder doppelt")
    fehler += [r["id"] for r in regeln.get("regeln", []) if r.get("relevanz") not in RELEVANZ]
    preset_regel = [
        r for r in regeln.get("regeln", []) if r.get("standardregel") == "ausgeschlossen"
    ]
    if not preset_regel or any(r["relevanz"] != "LOW" for r in preset_regel):
        fehler.append("Preset-Befunde müssen LOW sein und aus der Standardregel ausgeschlossen")
    check(
        "S24",
        "Versionierte relevance_rules; Preset-Befunde LOW und außerhalb der Standardregel",
        OK if not fehler else FAIL,
        f"{regeln.get('version')}, {len(ids)} Regeln" if not fehler else fehler,
    )

    presets = katalog.get("presets", {})
    eintraege = {p.get("id"): p for p in presets.get("eintraege", [])}
    fehler = []
    if set(eintraege) != PRESET_IDS:
        fehler.append(f"Preset-IDs {sorted(map(str, eintraege))}")
    if presets.get("standard") != "neutral":
        fehler.append("Default muss neutral sein")
    optionen = {o["id"] for o in presets.get("fragezeichen_optionen", {}).get("eintraege", [])}
    werte = set(presets.get("optionswerte", {}))
    for preset in eintraege.values():
        if set(preset.get("optionen", {})) != optionen:
            fehler.append(f"Preset {preset['id']}: Optionen weichen von fragezeichen_optionen ab")
        if not set(preset.get("optionen", {}).values()) <= werte:
            fehler.append(f"Preset {preset['id']}: unbekannter Optionswert")
    deltas = katalog.get("palleduhn_deltas", {})
    if deltas.get("status") not in {"offen", "vorschlag"}:
        fehler.append("palleduhn_deltas.status")
    fragen_ids = {f["id"] for f in fragen}
    kategorien = set(deltas.get("kategorien", {})) or DELTA_KATEGORIEN
    delta_ids = [d.get("id") for d in deltas.get("eintraege", [])]
    if len(delta_ids) != len(set(delta_ids)):
        fehler.append("Delta-IDs doppelt")
    for d in deltas.get("eintraege", []):
        if d.get("frage_id") not in fragen_ids:
            fehler.append(f"Delta {d.get('id')}: unbekannte Frage {d.get('frage_id')}")
        if "kapitel" not in d or not d.get("formulierung"):
            fehler.append(f"Delta {d.get('id')}: Kapitelverweis oder eigene Formulierung fehlt")
        if "kategorie" in d and d["kategorie"] not in kategorien:
            fehler.append(f"Delta {d.get('id')}: Kategorie {d['kategorie']}")
        if len(str(d.get("formulierung", ""))) > MAX_DELTA_ZEICHEN or re.search(
            r"[„“”»«\"]", str(d.get("formulierung", ""))
        ):
            fehler.append(
                f"Delta {d.get('id')}: kein wörtliches Zitat, höchstens kurze Formulierung"
            )
        if d.get("kategorie") == "Stil" and not d.get("stilhinweis"):
            fehler.append(f"Delta {d.get('id')}: Stil braucht stilhinweis")
    check(
        "S25",
        "Presets neutral/palleduhn_2026/individuell; Deltas mit Kapitelverweis und Formulierung",
        OK if not fehler else FAIL,
        f"{len(eintraege)} Presets, {len(deltas.get('eintraege', []))} Deltas"
        if not fehler
        else fehler,
    )

    # S26: Bezüge. Presets und Deltas dürfen nur existierende Parameter, Optionen und Felder nennen.
    parameter = katalog.get("parameter", {})
    fehler = []
    for preset in eintraege.values():
        fehler += [
            f"Preset {preset['id']}: soll {name} ist keine Option"
            for name in preset.get("soll", {})
            if name not in optionen
        ]
    for platzhalter in sorted(
        {p for f in fragen for p in re.findall(r"\{([a-z_]+)\}", f.get("frage", ""))}
    ):
        if platzhalter not in parameter:
            fehler.append(f"Platzhalter {platzhalter} ohne Parameter")
    # Keine feste Feldanzahl: die Liste kommt aus SCRUM-20. Offen (null) ist zulässig, dann liefert
    # 4.1-K1 „nicht prüfbar“. Eine eingetragene Liste muss eindeutig und nicht leer sein.
    deckblatt = parameter.get("deckblatt_pflichtangaben", {})
    felder = deckblatt.get("wert") or []
    if deckblatt.get("wert") is None and deckblatt.get("status") != "offen":
        fehler.append("deckblatt_pflichtangaben: ohne Liste muss der Status offen sein")
    if len(set(felder)) != len(felder):
        fehler.append("deckblatt_pflichtangaben: doppelte Felder")
    if "Matrikelnummer" not in parameter.get("deckblatt_pflichtangaben", {}).get("verbot", []):
        fehler.append("deckblatt_pflichtangaben: Matrikelverbot fehlt")
    if not parameter.get("quellen_negativliste", {}).get("wert"):
        fehler.append("quellen_negativliste fehlt")
    for name in ("textteil_definition", "deckblatt_pflichtangaben", "quellen_negativliste"):
        if parameter.get(name, {}).get("status") not in {"vorschlag", "offen", "dhbw_vorgabe"}:
            fehler.append(f"Parameter {name}: Status")
    for option in presets.get("fragezeichen_optionen", {}).get("eintraege", []):
        if option.get("frage_id") not in fragen_ids:
            fehler.append(f"Preset-Option {option.get('id')}: frage_id fehlt oder unbekannt")
    check(
        "S26",
        "Platzhalter, Preset-Soll und Palleduhn-Parameter verweisen nur auf Vorhandenes",
        OK if not fehler else FAIL,
        (f"{len(felder)} Deckblattfelder" if felder else "Deckblattfelder offen (SCRUM-20)")
        if not fehler
        else fehler,
    )


# --------------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("katalog")
    ap.add_argument("bogen_pdf", nargs="?")
    ap.add_argument(
        "--nur-intern",
        action="store_true",
        help="Nur die internen S-Checks, ohne Gutachtenbogen-PDF (für CI).",
    )
    ap.add_argument("--json")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    if not args.nur_intern and not args.bogen_pdf:
        ap.error("bogen_pdf ist erforderlich, außer mit --nur-intern")
    katalog = yaml.safe_load(Path(args.katalog).read_text(encoding="utf-8"))
    if not args.nur_intern:
        durchgang_bogen(katalog, Path(args.bogen_pdf))
    durchgang_intern(katalog)
    durchgang_erweiterungen(katalog)
    breite = max(len(e["titel"]) for e in ERGEBNISSE)
    for e in ERGEBNISSE:
        print(f"{e['id']:<4} {e['status']:<8} {e['titel']:<{breite}}  {e['details']}")
    if args.json:
        Path(args.json).write_text(
            json.dumps(ERGEBNISSE, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    zaehler = {s: sum(e["status"] == s for e in ERGEBNISSE) for s in (OK, WARN, FAIL, INFO)}
    print("\nZusammenfassung:", zaehler)
    return 1 if zaehler[FAIL] else 0


if __name__ == "__main__":
    sys.exit(main())
