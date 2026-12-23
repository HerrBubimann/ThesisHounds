"""Server-side API client; no browser requests to internal service addresses."""

import json
import math
import os
import re

import httpx

from frontend.egress import PinnedBackendTransport

MAX_BACKEND_RESPONSE_BYTES = 8_000_000
MAX_PDF_RESPONSE_BYTES = 30_000_000
# The only PUT route of the backend; every other PUT stays refused.
_PUT_PATH = re.compile(r"/api/v1/assessments/[0-9a-f-]{36}/human-aids/inputs")

# Fixed text only: backend detail, prompts and unknown codes never become UI messages.
DOMAIN_ERROR_MESSAGES = {
    (403, "PDF_OPERATOR_APPROVAL_REQUIRED"): (
        "Für diese exakte Datei fehlt die serverseitige Betreiberfreigabe als synthetisches "
        "oder öffentliches Testdokument. Die Datenschutzbestätigung ersetzt diese Freigabe nicht."
    ),
    (413, "PDF_IMPORT_SIZE_LIMIT"): "Die PDF überschreitet das konfigurierte Dateigrößenlimit.",
    (409, "PDF_INCOMPLETE_ADOPTION_BLOCKED"): "Unvollständige PDFs dürfen nicht übernommen werden.",
    (
        409,
        "PDF_PREVIEW_CONFIRMATION_REQUIRED",
    ): "Bitte die aktuelle PDF-Vorschau ausdrücklich bestätigen.",
    (
        409,
        "PDF_IMPORT_RETRY_NOT_ALLOWED",
    ): "Der Import läuft bereits oder hat drei Versuche erreicht.",
    (409, "REVIEW_REVISION_CONFLICT"): (
        "Der gespeicherte Stand wurde inzwischen geändert. Bitte den aktuellen Stand "
        "mit Ihrem Entwurf vergleichen und die Vergleichsbasis ausdrücklich übernehmen."
    ),
    (409, "DOCUMENT_VERSION_CHANGED"): (
        "Die Dokumentversion hat sich geändert. Bitte eine neue Begutachtung anlegen."
    ),
    (409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED"): (
        "Dokument oder Bewertungskatalog wurde geändert. Bitte eine neue Begutachtung anlegen."
    ),
    (409, "INDEPENDENT_REVIEW_INTEGRITY_FAILED"): (
        "Die Integritätsprüfung der Bewertungen ist fehlgeschlagen. "
        "Bitte eine neue Begutachtung anlegen."
    ),
    (409, "INDEPENDENT_REVIEW_BINDING_FAILED"): (
        "Die Bewertungen passen nicht mehr zu Dokument oder Katalog. "
        "Bitte eine neue Begutachtung anlegen."
    ),
    (409, "REVIEW_STATE_CONFLICT"): (
        "Diese Begutachtung ist abgeschlossen oder beschäftigt. Bitte den Status aktualisieren."
    ),
    (409, "INITIAL_REVIEW_ALREADY_SUBMITTED"): (
        "Die Erstbewertung wurde bereits freigegeben. Bitte den Status aktualisieren."
    ),
    (409, "INDEPENDENT_REVIEWS_INCOMPLETE"): (
        "Für die Vergleichsfreigabe müssen beide Erstbewertungen abgeschlossen sein. "
        "Bitte den Status aktualisieren."
    ),
    (409, "REVIEW_RELEASE_REQUIRED"): (
        "Bitte beide Erstbewertungen abschließen und anschließend den Vergleich freigeben."
    ),
    (409, "INDEPENDENT_HUMAN_REVIEW_REQUIRED"): (
        "Bitte zuerst die menschliche Erstbewertung abschließen und freigeben."
    ),
    (409, "AI_REVIEW_ALREADY_STARTED"): (
        "Die KI-Bewertung wurde bereits gestartet. Bitte den Status aktualisieren."
    ),
    (409, "REVIEW_SESSION_ACTIVE_OR_LIMIT"): (
        "Eine Zeitmessung läuft bereits oder das Sitzungslimit ist erreicht. "
        "Bitte den Status der Zeitmessung prüfen."
    ),
    (409, "NO_OWN_ACTIVE_REVIEW_SESSION"): (
        "Es läuft keine eigene Zeitmessung. Bitte den Status aktualisieren."
    ),
    (403, "MANUAL_ONLY_AI_DISABLED"): "Im rein menschlichen Modus sind KI-Funktionen gesperrt.",
    (403, "S1_EXECUTOR_DISABLED"): (
        "Schicht 1 (Katalog-Executor) ist in dieser Konfiguration deaktiviert."
    ),
    (409, "S1_RESULTS_UNAVAILABLE"): "Für diesen Fall liegen keine Schicht-1-Ergebnisse vor.",
    (403, "ORIGINAL_PDF_NOT_CLEARED_FOR_PREVIEW"): (
        "Die Original-PDF ist nicht mehr für die Vorschau freigegeben. "
        "Bitte die Textansicht verwenden und den Pilotkatalog prüfen lassen."
    ),
    (422, "REVIEW_IMPORT_CONFIRMATION_REQUIRED"): (
        "Bitte die Importvorschau prüfen und den Import ausdrücklich bestätigen."
    ),
    (422, "CATALOG_OCR_REQUIRED"): (
        "Der Katalog enthält keinen lesbaren Text (z. B. Scan). OCR wird nicht ausgeführt; "
        "bitte eine Textversion als PDF oder Word-Datei verwenden."
    ),
    (422, "CATALOG_STRUCTURE_NOT_RECOGNIZED"): (
        "Im Katalog wurden keine Kriterien erkannt. Es wurde nichts übernommen oder ergänzt."
    ),
    (422, "CATALOG_IMPORT_REJECTED"): (
        "Die Datei wurde abgelehnt: beschädigt, verschlüsselt, mit aktiven Inhalten oder "
        "über einem Limit. Es wurde nichts übernommen."
    ),
    (409, "CATALOG_DRAFT_REVISION_CONFLICT"): (
        "Der Katalogentwurf wurde inzwischen geändert. Bitte neu laden und erneut bearbeiten."
    ),
}


class BackendError(Exception):
    """A message safe for display in the dashboard."""


def request_backend(method: str, path: str, **kwargs) -> dict | list:
    return _request(method, path, **kwargs)


def request_pdf(path: str) -> bytes:
    """Binary original through exactly the same pinned server-side transport."""
    if not path.endswith("/original-pdf"):
        raise BackendError("Nicht freigegebenes Backend-Ziel.")
    return _request("GET", path, pdf=True)


def _request(method: str, path: str, *, pdf=False, **kwargs):
    base_url = os.getenv("BACKEND_URL", "http://backend:8000")
    try:
        target = httpx.URL(base_url)
        relative = httpx.URL(path)
    except httpx.InvalidURL:
        raise BackendError("Nicht freigegebenes Backend-Ziel.") from None
    if (
        target.scheme != "http"
        or target.host not in {"backend", "localhost", "127.0.0.1", "::1"}
        or target.port != 8000
        or target.userinfo
        or target.query
        or target.fragment
        or target.path not in {"", "/"}
        or relative.is_absolute_url
        or relative.query
        or relative.fragment
        or path.startswith("//")
        or not (
            method in {"GET", "POST", "DELETE"} or (method == "PUT" and _PUT_PATH.fullmatch(path))
        )
        or not set(kwargs) <= {"json"}
        or not (path == "/health" or path.startswith("/api/v1/"))
    ):
        raise BackendError("Nicht freigegebenes Backend-Ziel.")
    try:
        timeout = float(os.getenv("FRONTEND_REQUEST_TIMEOUT", "320")) if method == "POST" else 15
        if not math.isfinite(timeout) or not 0 < timeout <= 1800:
            raise ValueError("INVALID_REQUEST_TIMEOUT")
        with httpx.Client(
            base_url=base_url,
            trust_env=False,
            timeout=timeout,
            transport=PinnedBackendTransport(),
            follow_redirects=False,
        ) as client:
            with client.stream(method, path, follow_redirects=False, **kwargs) as response:
                if pdf and not response.is_error and not response.is_redirect:
                    if response.headers.get("content-type", "").split(";")[0] != "application/pdf":
                        raise ValueError("Expected PDF")
                    data = _read_bytes(response, max_bytes=MAX_PDF_RESPONSE_BYTES)
                    if not data.startswith(b"%PDF-"):
                        raise ValueError("Expected PDF")
                    return bytes(data)
                return read_response(response)
    except httpx.TimeoutException:
        raise BackendError(
            "Zeitlimit überschritten. Bitte die Serviceverfügbarkeit prüfen."
        ) from None
    except httpx.RequestError:
        raise BackendError("Backend nicht erreichbar. Bitte Docker-Services prüfen.") from None
    except ValueError:
        raise BackendError("Das Backend hat eine ungültige Antwort geliefert.") from None


def read_response(response):
    if response.is_redirect:
        raise BackendError("Backend-Weiterleitung ist nicht freigegeben.")
    if response.is_error:
        messages = {
            401: "Eine verifizierte Anmeldung ist erforderlich.",
            405: "Diese Schnittstelle erlaubt keine Änderung.",
            423: (
                "Gesperrt wegen eines Sicherheitsbefunds. Das betrifft KI-Start, Freigabe und "
                "Abschluss. Nur eine zulässige positive Prüfung unter „Lokale "
                "Dokumentsicherheit“ hebt die Sperre auf, nicht bei Sperrvermerk, Status "
                "BLOCKED oder nicht öffentlichen Dokumenten."
            ),
            422: "Eingabe entspricht nicht dem freigegebenen API-Schema.",
            403: "Aktion ist durch die Datenschutzrichtlinie gesperrt.",
            404: "Analyse, Agent oder Befund wurde nicht gefunden oder bereits bereinigt.",
            409: "Aktion ist im aktuellen Ausführungsstatus nicht möglich.",
            429: "Ein Ressourcenlimit oder Modellbudget wurde erreicht.",
            413: "Die Anfrage überschreitet das zulässige Größenlimit.",
            408: "Die Anfrage wurde nicht rechtzeitig vollständig übertragen.",
            502: "Der lokale Modelldienst hat eine fehlerhafte Antwort geliefert.",
            503: "Der lokale Modelldienst oder das konfigurierte Modell ist momentan "
            "nicht verfügbar.",
            504: "Die Modellantwort hat zu lange gedauert. Bitte später erneut versuchen.",
        }
        message = messages.get(response.status_code, "Backend-Anfrage fehlgeschlagen.")
        try:
            body = json.loads(_read_bytes(response))
        except (ValueError, UnicodeError):
            body = None
        code = body.get("code") if isinstance(body, dict) else None
        if isinstance(code, str):
            message = DOMAIN_ERROR_MESSAGES.get((response.status_code, code), message)
        raise BackendError(message)
    if response.status_code == 204:
        return {}
    data = json.loads(_read_bytes(response))
    if not isinstance(data, (dict, list)):
        raise ValueError("Expected object")
    return data


def _read_bytes(response, *, max_bytes=None):
    limit = MAX_BACKEND_RESPONSE_BYTES if max_bytes is None else max_bytes
    content = bytearray()
    for chunk in response.iter_bytes():
        if len(content) + len(chunk) > limit:
            raise BackendError("Die Backend-Antwort überschreitet das zulässige Größenlimit.")
        content.extend(chunk)
    return content
