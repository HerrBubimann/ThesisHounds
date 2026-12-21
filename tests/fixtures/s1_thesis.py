"""Synthetic layer-1 thesis (PA1 extent). No real document content; every name is invented.

``thesis()`` returns a complete, well-formed page map. Keyword overrides replace single pages or
parts so that a test can build exactly one deviation.
"""

PROSE = (
    "Das synthetische Verfahren wird anhand einer fiktiven Modellfabrik untersucht und "
    "nachvollziehbar beschrieben. Die Untersuchung folgt einem festen Vorgehen. "
) * 12

COVER = "\n".join(
    [
        "Duale Hochschule Baden-Württemberg Mosbach",
        "Projektarbeit",
        "Titel: Synthetisches Planungsmodell für eine Modellfabrik",
        "Verfasser: Alex Muster",
        "Studiengang: Wirtschaftsinformatik",
        "Bearbeitungszeitraum: 01.01.2026 - 31.03.2026",
        "Kurs: WI24A",
        "Studiengangsleitung: Prof. Dr. Beispiel",
        "Wissenschaftliche Betreuung: Dr. Lehr",
        "lehr@hochschule.example",
        "Ausbildungsbetrieb: Muster Werke GmbH",
        "Musterweg 1, 74821 Musterstadt",
        "Unternehmensbetreuung: B. Betrieb",
        "betrieb@firma.example",
    ]
)
DECLARATION = "Ehrenwörtliche Erklärung\nIch versichere, dass ich die Arbeit selbst verfasst habe."
CONTENTS = "\n".join(
    [
        "Inhaltsverzeichnis",
        "Abbildungsverzeichnis ... III",
        "1 Einleitung ... 1",
        "2 Grundlagen ... 4",
        "2.1 Begriffe ... 4",
        "2.2 Modelle ... 7",
        "3 Konzeption ... 10",
        "3.1 Anforderungen ... 10",
        "3.2 Entwurf ... 15",
        "4 Fazit ... 23",
        "Literaturverzeichnis ... 26",
    ]
)
FIGURES = "Abbildungsverzeichnis\nAbbildung 1: Synthetisches Modell ... 5"
BIBLIOGRAPHY = "\n".join(
    [
        "Literaturverzeichnis",
        "Anders, C. (2024): Planung in Modellfabriken. In: Journal of Synthetic Studies, "
        "Vol. 3, S. 1-20.",
        "Beispiel, D. (2023): Grundlagen der Planung. 2. Auflage, Musterverlag.",
        "Muster, A. (2025): Fertigungsmodelle. Proceedings of the Synthetic Conference, S. 5-9.",
        "Zweig, B. (2022): Prozessmodelle. In: Schulz, E. (Hrsg.): Sammelband, S. 30-45.",
    ]
)

# Text-part pages 1..25 (PA1: 20-30 pages). Page numbers of the PDF start after the front matter.
FRONT = {1: COVER, 2: DECLARATION, 3: CONTENTS, 4: FIGURES}
FIRST = 5


def body() -> dict[int, str]:
    pages = {}
    for offset in range(25):
        pages[FIRST + offset] = PROSE
    pages[FIRST] = "1 Einleitung\n" + PROSE + " (Anders 2024, S. 3)"
    pages[FIRST + 3] = (
        "2 Grundlagen\n2.1 Begriffe\n"
        + PROSE
        + " (Beispiel 2023, S. 12) und (Zweig 2022, S. 31)\n"
        + "Abbildung 1: Synthetisches Modell\nQuelle: Eigene Darstellung"
    )
    pages[FIRST + 6] = "2.2 Modelle\n" + PROSE + " (Muster 2025, S. 6)"
    pages[FIRST + 9] = "3 Konzeption\n3.1 Anforderungen\n" + PROSE + " (Anders 2024, S. 8)"
    pages[FIRST + 14] = "3.2 Entwurf\n" + PROSE
    pages[FIRST + 22] = "4 Fazit\n" + PROSE
    return pages


def thesis(**parts: str) -> dict[int, str]:
    """A complete synthetic PA1. ``parts`` may replace cover, declaration, contents, figures,
    bibliography or a page given as ``p<number>``."""
    pages = {**FRONT, **body()}
    named = {"cover": 1, "declaration": 2, "contents": 3, "figures": 4}
    for name, text in parts.items():
        if name in named:
            pages[named[name]] = text
        elif name.startswith("p"):
            pages[int(name[1:])] = text
    pages[FIRST + 25] = parts.get("bibliography", BIBLIOGRAPHY)
    return pages
