"""Self-contained print view of the human draft; no scripts, fonts or remote resources."""

from datetime import UTC, datetime
from html import escape
from zoneinfo import ZoneInfo

PRINT_CSS = """
@page { size: A4; margin: 22mm 20mm; }
* { box-sizing: border-box; }
body { font-family: Arial, Helvetica, sans-serif; color: #202735; line-height: 1.55;
  max-width: 820px; margin: 2rem auto; padding: 0 1.2rem; }
header { border-bottom: 2px solid #9f2338; margin-bottom: 1.4rem; padding-bottom: .6rem; }
h1 { font-size: 1.45rem; margin: 0 0 .3rem; }
.meta { color: #526071; font-size: .85rem; margin: 0; }
.notice { background: #fdf3dc; border: 1px solid #ecd9a6; border-radius: 6px;
  padding: .5rem .8rem; font-size: .82rem; margin: 1rem 0 1.4rem; }
pre { white-space: pre-wrap; word-wrap: break-word; font-family: inherit; font-size: .95rem;
  margin: 0; }
footer { margin-top: 2rem; border-top: 1px solid #d5dae2; padding-top: .5rem;
  color: #526071; font-size: .78rem; }
@media print { body { margin: 0; max-width: none; } .notice { break-inside: avoid; } }
"""


def draft_html(text: str, *, title: str, finalized: bool, generated_at: datetime | None = None):
    """Escape every value; the draft remains exactly the backend's deterministic text."""
    moment = (generated_at or datetime.now(UTC)).astimezone(ZoneInfo("Europe/Berlin"))
    status = (
        "Menschlich freigegebener Gutachtenentwurf"
        if finalized
        else "Entwurf · noch nicht menschlich freigegeben"
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="de"><head><meta charset="utf-8">'
        # The exported file loads nothing: no scripts, images, fonts or network requests.
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="robots" content="noindex">'
        f"<title>{escape(title)}</title><style>{PRINT_CSS}</style></head><body>"
        f"<header><h1>{escape(title)}</h1>"
        f'<p class="meta">{escape(status)} · Export {moment:%d.%m.%Y %H:%M}</p></header>'
        '<p class="notice">Enthält ausschließlich menschliche Entscheidungen und ausdrücklich '
        "übernommene Befunde. Keine KI-Note. Testbetrieb: kein offizielles DHBW-Dokument und "
        "keine revisionssichere Archivierung. Schutzklasse RESTRICTED.</p>"
        f"<main><pre>{escape(text)}</pre></main>"
        "<footer>ThesisHounds · lokaler Export · über die Druckfunktion des Browsers als PDF "
        "speicherbar</footer></body></html>\n"
    )
