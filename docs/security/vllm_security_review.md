# vLLM Security Review

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Technische Geltung: Kriterienkontext, unabhängige Bewertungen und Kalibrierungsbeispiele bleiben getrennte Datenflüsse. Der Dokumentationsabgleich erteilt keine neue Rechts-, Hochschul- oder Produktionsfreigabe.
<!-- /documentation-review -->

Stand 29.11.2026: experimenteller **PUBLIC-Pilot** implementiert. Hochschul-,
Produktions- und Privatdatenfreigabe bleiben **BLOCKED**.
[Bestehende Produktionsblocker](production_readiness.md) gelten unverändert.

## Kontrollen und belegte Grenzen

Reviewaufrufe laufen über LLMGateway/PrivacyPolicyEngine. vLLM benötigt expliziten
lokalen Pilotmodus, Modell-/Profil-/Dokumentbindung, vollständiges geprüftes
Safetensors-Manifest, feste Engineversion und autorisierten Endpunkt. Ein
Allowlistwert allein genügt nicht. Andere Klassifizierungen als PUBLIC, freie
Texteingaben und Legacy-Runstarts bleiben im Pilot gesperrt. Keine produktive Freigabevariable.

Der Adapter verwendet den bestehenden Client/Transport, keine SDK-Defaults.
Host/IP/Port/Pfade und DNS werden gepinnt; keine Redirects, Umgebungsproxys,
externen Tokenizer, Modellpulls oder Fehler-Fallbacks. Erlaubt sind `vllm:8000`
auf `172.30.40.3` oder explizite Loopbackziele auf 8001. Für standortübergreifenden
vLLM-Betrieb fehlt ein abgenommener TLS-/Serviceauthentisierungsadapter.

Die [Sicherheitsdokumentation von 0.34.0](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/usage/security.md)
warnt vor ungeschützten Endpunkten außerhalb der durch API-Key geschützten
Präfixe, darunter Health/Metrics und Betriebsfunktionen. Ein Key alleine genügt
nicht. Compose publiziert keinen vLLM-Port, nur der Backenddienst ist im dedizierten
internen Inferenznetz. Der Backendtransport erlaubt Models, Chat, Health, Version
und Metrics; Admin-/Reset-/Invocation- und Text-Completion-Pfade bleiben gesperrt.
Privilegierte lokale Hostprozesse werden dadurch nicht als Angreifer isoliert.

`VLLM_NO_USAGE_STATS=1` und `DO_NOT_TRACK=1` entsprechen dem
[offiziellen Opt-out](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/usage/usage_stats.md).
HF/Transformers sind offline, OTEL ist deaktiviert. Request-/Output-/Access-/Statslogs
sind im Serverprofil ausgeschaltet und Servercontainerlogs deaktiviert. Das ist
Konfiguration, kein beobachteter Beweis für fehlende Netzwerkversuche, Crashausgaben
oder Speicherreste. Tatsächliche Paket-/Logtests stehen aus.

SSE wird vollständig intern gesammelt und nach Protokoll-/Pydanticvalidierung
zurückgegeben. Die bestehende Assessmentfreigabe entscheidet über Sichtbarkeit.
Der Adapter erhält keine menschliche Erstbewertung. Ein HTTP-Mock-Test durchläuft
den registrierten PDF-Pilot bis zur menschlichen Finalisierung; keine menschlichen
Bewertungsmarker gelangen in den Modellkontext. vLLM-Aktivitätsmetriken bleiben
während eines offenen Embargos verborgen.

Jeder Request erhält zufällige serverseitige Request-ID und Cache-Salt. Die Antwort
gehört zur jeweiligen Coroutine, SSE muss eine stabile Modell-/Stream-ID haben.
Paralleltests prüfen Antwort-/Budget-/Scopezuordnung, keine echte GPU-KV-Isolation.
[Cacheisolation](inference_cache_isolation.md) beschreibt die noch nötige Abnahme.

## Lieferkette und Restannahmen

Version/Imageindex sind gepinnt, Reviewstart verwendet `pull_policy: never`.
Nicht-Root UID 2000, read-only Rootfs/Artefakte, Capability-Drop, no-new-privileges,
private IPC und Limits sind statisch geprüft. Laufende JIT-/Kernelkompatibilität
und ein aktueller SBOM-/Schwachstellenscan des vLLM-Images fehlen. Ein Digest ist
keine Sicherheitsfreigabe. Remote-Code, dynamische LoRA und Tools werden nicht aktiviert.

Beim Start wird der Snapshot vollständig gehasht, vor Dispatch werden Bestand und
Fingerprints geprüft. Read-only Mounts und vertrauenswürdige Betreiber bleiben
Annahmen. Ein kompromittierter Server wird damit nicht kryptografisch attestiert;
privilegierte Änderungen mit gleichen Metadaten können die schnelle Prüfung umgehen.
Tokenizer und Chattemplate müssen neben Gewichten geprüft werden.

## Noch erforderliche echte Abnahme

1. Freigegebenen Linux-/WSL2-GPU-Host, gepinntes Image und geprüftes kleines Modell
   bereitstellen; keine vertraulichen Dokumente oder Beschaffungscaches montieren.
2. Start, Dateiintegrität, echte Anwendungsschemas, SSE/Usage, Kontextüberschreitung,
   Timeout, Cancel, Überlast/OOM und Neustart praktisch testen.
3. IPv4/IPv6, DNS, Hostgateway, Proxys und fremde Netze mit kontrollierten
   synthetischen Senken prüfen. Positive Kontrollen, Dropzähler/Paketmitschnitte
   während Start, Idle, Laden, Inferenz, Fehler und Shutdown erfassen.
4. Canaries in verworfenen Antworten, stderr, Debug-/Crashlogs, Caches, Compile-
   bereichen und Metriken suchen. Datenfreie Zusammenfassung freigeben; Rohdaten
   verbleiben im Prüfbereich. Auch blockierte Verbindungsversuche dokumentieren.
5. Cachelebenszyklus, Bereinigung und Fachqualität unabhängig abnehmen. Identitäten,
   TLS, Speicher/Backups/Löschung und institutionelle Verantwortlichkeiten klären.

Die Ollama-CI-Netzwerkprobe attestiert vLLM nicht. Docker war hier nicht erreichbar;
kein Paketmitschnitt einer laufenden vLLM-Instanz und keine vertrauliche Verarbeitung
fanden statt. CI verwendet weiterhin synthetische Daten und Mockendpunkte ohne GPU.
Self-Hosted Runner wurden nicht eingerichtet.
