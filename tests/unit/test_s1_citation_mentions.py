"""Citation forms for layer 1 (H2): the Palleduhn bracket form and multiple citations."""

from app.research import citation_mentions as cs


def found(text):
    return cs.mentions({1: text})


def test_palleduhn_bracket_form_with_page_is_recognised():
    (mention,) = found("Wie gezeigt [Müller (2020), S. 5] gilt das.")
    assert (mention.style, mention.author, mention.year, mention.has_page) == (
        cs.HARVARD_BRACKET,
        "Müller",
        2020,
        True,
    )


def test_every_work_of_a_multiple_citation_is_its_own_mention():
    bracket = found("Belegt [vgl. Meier (2019); Schulz (2021), S. 3].")
    assert [(m.author, m.year) for m in bracket] == [("Meier", 2019), ("Schulz", 2021)]
    assert [m.has_page for m in bracket] == [False, True]
    paren = found("Belegt (vgl. Meier 2019; Schulz et al. 2021, S. 4).")
    assert {m.style for m in paren} == {cs.HARVARD}
    assert [(m.author, m.year) for m in paren] == [("Meier", 2019), ("Schulz", 2021)]


def test_amounts_and_numbers_in_parentheses_are_no_citations():
    assert not found("Der Umsatz (2,5 Mio. Euro) stieg (siehe Tabelle 2).")


def test_palleduhn_preset_expects_the_bracket_form_only():
    mixed = found("Erstens [Müller (2020), S. 5], zweitens (Meier 2019, S. 3) und [3].")
    deviating = cs.preset_deviations("palleduhn_2026", mixed)
    assert {m.style for m in deviating} == {cs.HARVARD, cs.NUMERIC}
    assert cs.preset_deviations("neutral", mixed) == []


def test_narrative_multiword_ranges_suffixes_and_code_indexing():
    text = (
        "Wie van der Aalst (2016, S. 12) und Müller (2020a) zeigen, liefert arr[1] Werte [1, 2] "
        "sowie [3-5] laut Statistisches Bundesamt (2024). Im Stand (2024) bleibt dies offen."
    )
    mentions = found(text)
    authors = [(m.author, m.year, m.year_suffix, m.has_page) for m in mentions if m.author]
    assert ("van der Aalst", 2016, "", True) in authors
    assert ("Müller", 2020, "a", False) in authors
    assert ("Statistisches Bundesamt", 2024, "", False) in authors
    assert not any(m.author == "Stand" for m in mentions)
    nums = [m.number for m in mentions if m.style == cs.NUMERIC]
    # arr[1] is code indexing (no leading boundary), while [1, 2] and [3-5] expand cleanly.
    assert nums == ["1", "2", "3", "4", "5"]


def test_bibliography_merges_pdf_wrapped_continuation_lines_and_matches_suffixes():
    pages = {
        1: "1 Einleitung\nText (Müller 2020a) und (Müller 2020b).",
        2: (
            "Literaturverzeichnis\n"
            "Müller, A. (2020a): Erster Beitrag.\n"
            "https://example.invalid/a\n"
            "Müller, A. (2020b): Zweiter Beitrag.\n"
            "doi:10.5555/second"
        ),
    }
    entries = cs.bibliography(pages)
    assert len(entries) == 2
    assert "https://example.invalid/a" in entries[0].raw and entries[0].year_suffix == "a"
    assert "doi:10.5555/second" in entries[1].raw and entries[1].year_suffix == "b"
    mentions = cs.mentions(pages)
    assert cs.matches(mentions[0], entries[0]) and not cs.matches(mentions[0], entries[1])
    assert cs.matches(mentions[1], entries[1]) and not cs.matches(mentions[1], entries[0])
