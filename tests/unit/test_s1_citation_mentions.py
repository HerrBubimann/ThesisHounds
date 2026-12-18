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
