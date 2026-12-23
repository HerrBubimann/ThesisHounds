"""Model- and document-derived text never reaches a Streamlit Markdown sink.

Streamlit renders Markdown (links, remote images, colour/badge directives) in
``st.markdown``/``st.write``/``st.caption``/status boxes and in widget labels and
tooltips. A remote image in such a sink makes the reviewer's browser issue a
request past the server-side default-deny egress (beacon/exfiltration), and
directives can spoof "verified" badges. Untrusted fields therefore go through
``st.text``/``st.code``/``st.json`` only. This static check is a regression
guard, not proof that every possible Markdown path is covered (helper functions
and cross-module data flow are not traced); a browser network capture behind a
CSP proxy remains a go-live gate. Any receiver is checked (``st``, columns,
containers, sidebar), and local variables assigned from an untrusted field are
tracked within the module.
"""

import ast
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

# Streamlit calls that interpret their text argument, label or tooltip as Markdown.
MARKDOWN_SINKS = frozenset(
    {
        "markdown",
        "write",
        "caption",
        "info",
        "warning",
        "error",
        "success",
        "toast",
        "title",
        "header",
        "subheader",
        "expander",
        "tabs",
        "checkbox",
        "radio",
        "button",
        "metric",
        "popover",
    }
)
# Response fields that carry model output, thesis text or imported report text.
UNTRUSTED_FIELDS = frozenset(
    {
        "description",
        "certainty_reason",
        "passage",
        "response",
        "rationale",
        "exact_text",
        "quote",
        "statement",
        "panel_consensus",
        "excerpt",
        "chapter",
        "reason",
        "reason_for_no",
        "claim",
        "model",
    }
)
LABEL_KEYWORDS = frozenset({None, "label", "help", "body", "options"})


def _untrusted_reads(node):
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Subscript)
            and isinstance(sub.slice, ast.Constant)
            and sub.slice.value in UNTRUSTED_FIELDS
        ):
            yield sub.slice.value
        if (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and sub.func.attr == "get"
            and sub.args
            and isinstance(sub.args[0], ast.Constant)
            and sub.args[0].value in UNTRUSTED_FIELDS
        ):
            yield sub.args[0].value


def _tainted_names(tree) -> dict[str, str]:
    """Module-wide, flow-insensitive: names ever assigned from an untrusted field."""
    tainted = {}
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign | ast.AnnAssign)
            and node.value is not None
            # Collections/comprehensions are filters over records, not rendered text.
            and not isinstance(
                node.value, ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp | ast.List
            )
        ):
            fields = list(_untrusted_reads(node.value))
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if fields and isinstance(target, ast.Name):
                    tainted[target.id] = fields[0]
    return tainted


def markdown_sink_violations(source: str, name: str = "<source>") -> list[str]:
    tree = ast.parse(source)
    tainted = _tainted_names(tree)
    violations = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in MARKDOWN_SINKS
        ):
            continue
        receiver = ast.unparse(node.func.value)
        arguments = [*node.args, *(k.value for k in node.keywords if k.arg in LABEL_KEYWORDS)]
        for argument in arguments:
            fields = list(_untrusted_reads(argument))
            fields += [
                tainted[sub.id]
                for sub in ast.walk(argument)
                if isinstance(sub, ast.Name) and sub.id in tainted
            ]
            for field in fields:
                violations.append(f"{name}:{node.lineno} {receiver}.{node.func.attr} <- {field}")
    return violations


def test_frontend_never_renders_untrusted_fields_as_markdown():
    files = sorted(FRONTEND.glob("*.py"))
    assert files, "frontend sources not found"
    violations = [
        v
        for path in files
        for v in markdown_sink_violations(path.read_text(encoding="utf-8"), path.name)
    ]
    assert violations == []


def test_guard_detects_markdown_label_and_tooltip_sinks():
    # The guard itself must flag the patterns that previously existed in the frontend.
    source = (
        "with st.expander('Offene Prüfung · ' + finding['description']):\n    pass\n"
        "st.markdown(f\"**{finding['description']}**\")\n"
        "st.caption('Belegsicherheit: ' + finding.get('certainty_reason', ''))\n"
        "st.write(entry['response'])\n"
        "st.checkbox('x', help=item['passage'])\n"
    )
    assert len(markdown_sink_violations(source)) == 5


def test_guard_follows_other_receivers_variables_and_author_controlled_fields():
    # Runde-2 bypass classes: column/sidebar receivers, a local variable in between,
    # the chapter title written by the author and the model name from cluster output.
    source = (
        "col.caption(evidence['chapter'])\n"
        "st.sidebar.markdown(item['reason'])\n"
        "model = entry.get('model', '-')\n"
        "st.caption(f'Modell: {model}')\n"
    )
    assert len(markdown_sink_violations(source)) == 3


def test_guard_allows_plain_text_sinks():
    source = (
        "st.text(finding['description'])\n"
        "st.code(entry['response'])\n"
        "st.json({'quote': span['exact_text']})\n"
        "st.caption('Kriterium ' + finding['criterion_id'])\n"
    )
    assert markdown_sink_violations(source) == []
