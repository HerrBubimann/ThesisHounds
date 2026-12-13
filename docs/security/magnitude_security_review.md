# Magnitude Security Review

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Technische Geltung: Kriterienkontext, unabhängige Bewertungen und Kalibrierungsbeispiele bleiben getrennte Datenflüsse. Der Dokumentationsabgleich erteilt keine neue Rechts-, Hochschul- oder Produktionsfreigabe.
<!-- /documentation-review -->

Datum: **29.11.2026**. Status: **optionaler PUBLIC-Pilot implementiert, reale Abnahme offen**.
Dies ist eine technische Prüfung der Integration, keine Hochschul-, Datenschutz- oder
Produktionsfreigabe. Die [bestehenden Produktionssperren](production_readiness.md)
und die Defaultklassifizierung RESTRICTED bleiben bestehen. Vertrauliche Arbeiten
dürfen mit dieser Änderung weiterhin nicht verarbeitet werden.

## Prüfumfang und Befunde

Primärquellen, Commitstand und Aktivierung stehen in der [Integrationsanleitung](../infrastructure/magnitude.md).
API-/Konfigurationsdokumentation und ausgewählte Quellcodepfade wurden gelesen.
Die tatsächlich installierte Engine, Binärdateien, Container-Layer und laufender
Netzwerkverkehr konnten nicht untersucht werden: kein auffindbares Magnitude,
kein erreichbarer Docker-Daemon. Es wird daher weder Telemetriefreiheit noch
Netzwerkisolation noch Kontexttrennung als empirisch bestätigt ausgewiesen.

| Risiko / Grenze | Nachweis aus der Prüfung | Erforderliche Abnahme |
|---|---|---|
| Cloudweiterleitung | Eigene Cloud-Proxy-Routen existieren neben lokalen Routen | Exakte lokale Pfade begrenzen, Cloudpfade sperren, keine Cloudkonten/Credentials im Testdienst |
| Benutzerdefinierte externe Provider | `providers` in offizieller Konfiguration | Leere geprüfte Providerkonfiguration und unabhängige Egresssperre |
| Download/Updates | Netzwerkfähige Verwaltung und Updateprüfung | Beschaffung getrennt; Reviewbetrieb ohne Internet/DNS-Egress, keine Pull-/Updateaktionen |
| Gemeinsame KV-Prefixzustände | Modellbezogener gemeinsamer Cache, Partitionen vorhanden | Salt-/Cacheabschaltung und Parallel-/Löschtests auf gepinntem Release |
| Logs und lokaler State | Persistentes `/data`, Logs und Browser-/Verwaltungsfunktionen | Inhaltsprüfung mit synthetischen Canaries, Zugriffskontrolle, Lösch-/Backupnachweis |
| Ein gemeinsamer Netzwerkschlüssel | Containerzugriff kann auch Verwaltung erlauben | Backendzugriff auf minimale Inferenzpfade begrenzen, keinen UI-Port publizieren |
| Offloading / Ressourcenlast | RAM-/SSD-Nutzung zusätzlich zur GPU | OOM-/I/O-/DoS-Lasttest, Scratch- und Volumengrenzen, keine gemeinsamen Dokumentvolumes |
| JSON-Constraint-Relaxationen | Best-effort-Grammatik; `strict` allein genügt nicht | Echte Anwendungsschemas validieren; Gatewayprüfung und Fail-Closed beibehalten |

Die [Konfigurationsreferenz](https://docs.magnitude.dev/reference/configuration-file)
beschreibt unter anderem eigene Providerendpunkte und Updateoptionen. Eine lokale
Base-URL allein ist damit keine hinreichende Vertrauensgrenze. Aus dieser Fähigkeit
folgt nicht, dass jeder lokale Chat automatisch extern weitergeleitet wird.

Im geprüften [Serverrouting](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/packages/acn/src/server.ts)
liegen `/inference/v1` und `/inference/v1/proxies/codex` auf verschiedenen Routen.
Der [Gatewaycode](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/packages/acn/src/inference-gateway.ts)
enthält explizite OpenAI-/Anthropic-Ziele für Proxyfunktionen. Eine spätere
ThesisHounds-Anbindung darf ausschließlich die nachgewiesenen lokalen Inferenzpfade
nutzen, keine generische URL-/Pfadweiterleitung. SDK-Defaults, Proxys aus der
Umgebung, Redirects, Modellaliaswechsel und externe Fehler-Fallbacks bleiben verboten.

## Kontexttrennung und Cachelebenszyklus

Der [Prefixcache](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/scheduler/src/prefix_cache.rs)
gehört einem geladenen Modell. Die Schlüssel berücksichtigen eine optionale
Partition; Anfragen ohne Partition teilen einen eigenen gemeinsamen Bereich.
Der [Chatrequest](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/serving/src/chat.rs)
kennt `cache_prompt` (standardmäßig aktiv) und `cache_salt`. Ohne Cachefreigabe
wird kein Prefixcache verwendet. Der
[Release 0.3.8](https://github.com/magnitudedev/magnitude/releases/tag/%40magnitudedev/cli%400.3.8)
nennt die Salt-Erweiterung ausdrücklich. Das ist Quellcode-/Releaseevidenz, kein
hier ausgeführter Isolationstest.

Der Adapter setzt `cache_prompt=false` und einen neuen zufälligen Salt je Aufruf.
Geteiltes Caching erst nach Abnahme mit vom Server
erzeugtem, nicht inhaltsbasiertem Salt pro autorisiertem Review-/Dokumentscope;
Clients und Dokumenttexte dürfen ihn nicht bestimmen. Parallel zwei Sessions mit
gleichem langem Prefix, unterschiedlichen Canaries und verschiedenen Scopes
ausführen. Ergebnisse, Wiederverwendung/Timings und unerlaubtes Warten/Teilen
prüfen; Gegenprobe mit gleichem Salt nur in demselben erlaubten Scope. Ein reiner
Ausgabetest beweist nicht die Abwesenheit von Timingseitenkanälen.

Zusätzlich Abbruch, Timeout, Agentenende, TTL/Delete, Neustart, Modellwechsel und
OOM testen. Nachweise zu VRAM-/RAM-/Scratch-/Log-Löschung und Residenz benötigen
Instrumentierung oder Codeaudit. Die vorhandene Gateway-Semaphore garantiert
keine Bereinigung engineinterner Caches. Weder Verschlüsselung noch sichere
Speicherüberschreibung noch mandantenfähige Isolation wird hier behauptet.

## Tatsächliche Netzwerkprüfung: noch ausstehend

Die Prüfung auf diesem Rechner beschränkte sich auf Dienst-/Toolverfügbarkeit
und Tests, die unerlaubte Ziele vor dem Socketdispatch abweisen. Ein Paketmitschnitt
einer laufenden Magnitude-Instanz fehlt. Diese Tests dürfen nicht als beobachteter
Engine-Egress ausgegeben werden. Die bestehende
`infrastructure/security/scripts/network_acceptance.py` prüft den Ollama-Mockstack;
sie ist unverändert und attestiert Magnitude nicht. Der neue Standalone-Stack ist
statisch geprüft; sein tatsächlicher Start und Egress bleiben separat offen.

Auf einem freigegebenen isolierten Zielhost ist folgender Versuch erforderlich:

1. Image/Build/Artefaktdigests erfassen. Image und Modelle außerhalb der Reviewzone
   vorab beziehen und prüfen. Keine Dokumente oder Cloudcredentials montieren.
2. Eigenes internes Netz mit Default-Deny für IPv4/IPv6, DNS, Hostgateway und
   öffentliche/private fremde Ziele einrichten. Nur der autorisierte API-Client
   darf die geprüften lokalen Inferenzpfade erreichen. Keine Hostnetzwerke.
3. Netzwerk-Namespace-Verkehr und Firewall-Dropzähler während Start, Leerlauf,
   Discovery, Laden, Inferenz, Parallelbetrieb, Fehler, Shutdown und Updateintervall
   aufzeichnen. Lokale synthetische Senken für DNS, HTTP(S), Proxy und Hostgateway
   verwenden; positive Kontrollen müssen deren Erreichbarkeit aus der Kontrollzone
   belegen. Keine öffentlichen APIs als Testempfänger verwenden.
4. Bei blockiertem Internet müssen erlaubte Inferenz und Schemaantworten weiter
   funktionieren. Fehlende Modelle müssen ohne Download und ohne Fallback scheitern.
   Sowohl erfolgreiche Verbindungen als auch blockierte Verbindungsversuche erfassen.
5. Datenfreie Prüfzusammenfassung mit Version, Zeitfenster, kontrollierten Zielen,
   erlaubten/verbotenen Verbindungen und offenen Punkten abzeichnen. Mitschnitte,
   Schlüssel und eventuelle Inhalte bleiben im autorisierten Prüfbereich.

`HF_HUB_OFFLINE`, `DO_NOT_TRACK` oder ähnliche Umgebungsvariablen im bestehenden
Backend sind kein Nachweis für Magnitudes Verhalten. Auch ein internes Compose-Netz
ersetzt keine Prüfung von DNS-, Host- und anderen erreichbaren Netzen.

## Bestehende und neue Regressionen

`tests/security/test_magnitude_boundary.py` prüft, dass Magnitude-Metadaten und
eine erweiterte Providerliste keine Dispatchberechtigung erteilen. PUBLIC,
INTERNAL, CONFIDENTIAL, RESTRICTED und fehlende Klassifizierung bleiben gesperrt;
kein Ersatzprovider erhält Inhalte. Die Transporttests blockieren Magnitude-,
Cloud- und Proxy-Pfade vor dem Netzwerksink. Die Auswahl erfolgt ausschließlich
innerhalb des bestehenden `local_pilot` mit `LOCAL_INFERENCE_PROVIDER=magnitude`,
GGUF-Prüfung, exakter Modell-/Profilbindung und ausdrücklicher Providerpolicy.
Die bestehende Ollama-Testsuite deckt Schemafehler, Timeouts, gescheiterte Inferenz,
Digestwechsel, DNS/Redirects und fehlende externe Fallbacks weiterhin ab.

`tests/security/test_magnitude_pilot.py` prüft zusätzlich den vollständig
konfigurierten Piloten: weiterhin kein nichtöffentliches Dispatch, keine fremden
Ziele, DNS-Rebinding oder geänderten Artefakte. Provider-Vertragstests prüfen
Schemafehler, JSON/SSE, Usage, Größenlimits, Timeout und Cancel. Integrationstests
führen den vollständigen PDF-Begutachtungsablauf über den tatsächlichen Adapter
mit Mock-HTTP aus und prüfen serielle Aufrufe mit verschiedenen Salts/Request-IDs.

Der Standalone-Stack begrenzt Rechte, Netz, DNS und Ressourcen, verlangt einen
geprüften Imagedigest, mountet nur GGUF/Seed/Startskript schreibgeschützt und hält
State/Logs in tmpfs. Containerlogs sind aus. Dies ersetzt keinen Laufzeitnachweis.
CI verwendet synthetische Daten und Mockendpunkte; die Antworten orientieren sich
am geprüften Upstream-Protokoll. GPU-, Modell-, Cache- und Egresstests gehören
weiterhin separat auf abgenommene Infrastruktur.

Offen bleiben institutionelle Betreiberverantwortung, Identitäten, geprüfte
Artefakte/Lizenzen, Speicher/Backups/Löschung, Datenschutzbewertung, Netzwerkabnahme,
wissenschaftliche Qualität und Risikoannahme. Kein Betreiber oder Gutachter hat
durch diese technische Dokumentation eine Freigabe erklärt.
