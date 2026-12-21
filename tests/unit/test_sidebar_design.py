"""Static expander scope/contrast regression; deliberately not a browser-rendering claim."""

import re

import pytest

from frontend.design import CSS


def rules(css):
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css.replace("<style>", "")):
        declarations = dict(re.findall(r"([\w-]+)\s*:\s*([^;]+);?", body))
        for selector in selectors.split(","):
            yield selector.strip(), declarations


def declarations(selector):
    return next((body for candidate, body in rules(CSS) if candidate == selector), {})


def resolve(color):
    if color.startswith("var("):
        color = declarations(":root")[color[4:-1]]
    return color


def expander_background(area, css=CSS):
    # Evaluate our descendant-only details rules by attribute specificity, then source order.
    applicable = []
    for order, (selector, body) in enumerate(rules(css)):
        if not re.fullmatch(r'(?:\[data-testid="\w+"\]\s+)+details', selector):
            continue
        contexts = re.findall(r'data-testid="(\w+)"', selector)
        if any(context not in {area, "stExpander"} for context in contexts):
            continue
        if "background" in body:
            applicable.append((len(contexts), order, body["background"]))
    assert applicable, "Expander background must have a defined scoped surface"
    return max(applicable)[2]


def contrast(foreground, background):
    def luminance(color):
        value = resolve(color).strip().lstrip("#")
        if len(value) == 3:
            value = "".join(character * 2 for character in value)
        channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return sum(
            weight * channel
            for weight, channel in zip((0.2126, 0.7152, 0.0722), linear, strict=True)
        )

    first, second = sorted((luminance(foreground), luminance(background)))
    return (second + 0.05) / (first + 0.05)


@pytest.mark.parametrize(
    "area,root", [("stSidebar", '[data-testid="stSidebar"]'), ("stMain", ".stApp")]
)
def test_expander_text_has_readable_contrast_on_its_effective_scoped_background(area, root):
    assert contrast(declarations(root)["color"], expander_background(area)) >= 4.5


@pytest.mark.parametrize(
    "state", ['button[kind="tertiary"]', 'button[kind="tertiary"]:hover', 'button[kind="primary"]']
)
def test_sidebar_navigation_stays_readable_in_normal_hover_and_selected_states(state):
    properties = declarations('[data-testid="stSidebar"] ' + state)
    foreground = properties.get("color", declarations('[data-testid="stSidebar"]')["color"])
    background = properties.get("background", "transparent")
    if background == "transparent":
        background = expander_background("stSidebar")
    assert contrast(foreground, background) >= 4.5
