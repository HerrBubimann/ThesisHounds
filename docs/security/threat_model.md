# Threat model and trust boundaries

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Zusätzliche geprüfte Grenze: Kalibrierungsinformationen dürfen nicht durch Interpretationsfelder in Kontrollbedingungen gelangen. Beschädigte Konfiguration scheitert geschlossen, ohne rohe Fehlertexte im Labreport.
<!-- /documentation-review -->

## Optionaler Magnitude-Pilot: Ergänzung 29.11.2026

Der optionale PUBLIC-Adapter übernimmt die vorhandenen Pilot-/ACL-/Human-First-
Grenzen. Zusätzliche Angriffsflächen sind Cloudproxy-/Verwaltungsrouten neben der
Inferenz-API, ein Schlüssel auch für die Browseranwendung, externe Provider in
Seedkonfigurationen, Modell-ID ohne serverseitige Gewichtsattestierung und
engineinterne Prefixcaches/Logs. Der Transport erlaubt nur drei lokale Pfade,
pinnt DNS/IP und blockiert Redirects. Der Adapter prüft die lokale einzelne GGUF,
deaktiviert Promptcaching, setzt neue Salts und verwendet einen residenten
Modellaufruf gleichzeitig. Kein neuer Agenten- oder Toolausführungspfad.

Der getrennte CPU-Stack veröffentlicht keinen Engineport und beschränkt Rechte,
Netz, DNS und Ressourcen; State und Logs liegen in tmpfs. Geprüfte Imagedigests
und Seeddateien liefert der Betreiber. Hostzugriff, Modellzuordnung, Cache-/Swap-
Löschung und Egress bleiben vor realer Nutzung auf dem Zielhost nachzuweisen.
Die Softwaretests verwenden kontrolliertes HTTP und bestätigen keine reale
Modell-/Netzwerksicherheit. [Security Review](magnitude_security_review.md).

## Document Security: aktueller Stand 27.11.2026

Assets: Originalarbeiten, extrahierte Texte, vertrauliche Ableitungen,
Bewertungsintegrität, Kriterienkataloge, Modelldigests, menschliche Erstbewertung
und Sicherheitsentscheidungen. Angreifer kontrollieren Dokumentbytes,
Literaturmetadaten oder Modellantworten, erhalten dadurch jedoch keine
Backend-/OS-Identität. Kompromittierter Backendcode oder privilegierter Hostzugriff
liegt außerhalb der Anwendungsrechtegarantie.

| Bedrohung | Bestehender Pfad / ergänzte Kontrolle | Restgrenze |
|---|---|---|
| PDF-Aktion/Parserexploit | gemeinsamer Worker, aktive/verschlüsselte Inhalte abweisen, Ressourcenlimits, Python-Socket-/Prozess-/Schreibverbot | native Exploits, kein geprüfter OS-Netzwerksandbox; private Dokumente gesperrt |
| versteckte bewertungsbezogene Anweisung | Text-/Unicode-/Layoutindikatoren, Quarantäne, Review nach unabhängiger Erstbewertung | Bild/OCR, komplexes Layout und paraphrasierte/kodierte Angriffe unvollständig |
| Modell kompromittiert Agentenplan | Specs bleiben Vorschläge; Factory/Registry prüfen Owner, Parent, Scope und Rechte | fachlich plausible unnötige Spezialisten möglich; Budgets begrenzen Ressourcen |
| Modell fordert fremde Daten/Tools | dokumentgebundene Tool-Firewall und aktueller Agentkontext, read/process, feste Zwecke/Parameter | kein Schutz gegen beliebigen Python-Code im Backend |
| strukturierte Ausgabe versteckt Aktion/Note | Raw-JSON-Feldprüfung vor Pydantic, danach Schemata/Evidenz/Kriterienabdeckung | formal gültige falsche oder unterdrückende Aussage bleibt möglich |
| indirekte Literaturinjektion | untrusted Quellenfelder, Labels/Scope und geschlossene Research-Runtime | lokale Snapshots können fachlich manipuliert/veraltet sein |
| Sicherheitswarnung verzerrt Erstbewertung | detaillierte Befunde erst nach eingefrorenem Erstreview; Verdacht verändert keine Note | technische Upload-/Pausenmeldungen vorab sichtbar; Nutzerstudie fehlt |
| menschliche Freigabe entkräftet Policy | nur PUBLIC ohne Sperrvermerk, exact Finding-IDs, keine BLOCKED-Freigabe | Fehlentscheidung eines berechtigten Menschen; kein revisionssicheres Produktionsaudit |
| Scanüberlastung/abgeschnittene Befunde | Parser-/Text-/Findinglimits, Überschreitung blockiert | legitime große/komplexe PDFs können abgelehnt werden |

Die [vollständige Pfadübersicht](prompt_injection.md), [PDF-Grenzen](pdf_security.md)
und [Agentenprüfungen](agent_security.md) konkretisieren diese Grenzen.

## Optionaler vLLM-Pilot: Ergänzung 29.11.2026

Zusammenfassung aus dem [vLLM Security Review](vllm_security_review.md); alle
Kontrollen sind nur mit Mocks bzw. statisch geprüft.

| Bedrohung | Kontrolle | Restgrenze |
|---|---|---|
| ungeschützte vLLM-Endpunkte (Health, Metrics, Betriebsfunktionen) | kein veröffentlichter Port, eigenes internes Netz, Bearerkey, Transport-Allowlist fester Pfade | privilegierte Hostprozesse; keine laufende Netzabnahme |
| ausgetauschte oder ergänzte Modelldateien | vollständiges SHA-256-Manifest beim Start, Fingerprint-Recheck vor Dispatch, read-only Mounts | keine kryptografische Attestierung eines kompromittierten Servers |
| Querverbindung zwischen Anfragen über den KV-Cache | Prefix Caching aus, zufällige Request-ID und Cache-Salt je Anfrage | echte GPU-Cacheisolation nicht abgenommen ([Cacheisolation](inference_cache_isolation.md)) |
| Rückschluss auf KI-Aktivität vor der Freigabe | vLLM-Aktivitätsmetriken während eines offenen Embargos unterdrückt | nur Serveraggregate; Hostsampler fehlt |
| Telemetrie oder Downloads aus dem Server | `VLLM_NO_USAGE_STATS`, HF-Offline, `pull_policy: never`, keine Containerlogs | Konfiguration, kein beobachteter Paketnachweis |
Der optionale lokale Klassifikator ist nicht freigegeben/empirisch getestet.
PUBLIC-Pilot und deterministische Tests sind möglich; private Verarbeitung,
SSO, Zielhost-/Netz-/Speicherabnahme bleiben blockiert. Nachfolgende Abschnitte
sind historische Stände; ihre absoluten Aussagen zu ausschließlich synthetischen
Eingängen werden durch den aktuellen kontrollierten PUBLIC-Pilot präzisiert.

## Folgeaudit: Transport und Bereitstellung (27.11.2026)

| STRIDE | Konkreter Pfad | Ergänzte Kontrolle | Offene Grenze |
|---|---|---|---|
| Spoofing / Disclosure | manipulierte Backend-DNS-Antwort im Frontend | alle IPs prüfen, einmal numerisch verbinden; keine Redirects/Proxys | Browser-/Hostabnahme |
| Tampering | mutable Ollama-Tags/fehlende Modellprovenienz | volle Servermanifest-Digests und Freigaben vor Download und Promptversand | Gewichtsbytes/Serverintegrität, Race mit privilegiertem Operator |
| Disclosure / Privilege | Provisioning erbt Inferenznetz/-Volume einer aktiven Anwendung | eigenes Projekt/Netz, nur Modell-Volume, aktive Nutzung ablehnen | kein verteilter Operatorlock |
| Disclosure | Bibliografie-Derivat verliert Taint/Analysebereich | Eintragsklasse und Scope, Maximumregel, Fremdscope-Deny vor Modellaufruf | künftige Adapter prüfen |
| Denial of service | große/langsame Bodies oder unbeschränkte Antwort | vor Handler begrenzen, 15-s-Bodydeadline, 8-MB-Antworten, Modellgesamtdeadline | Zielhostquoten/Mehrbenutzerlast |
| Repudiation | Scannergate wird mit Schwachstellenfreiheit verwechselt | vollständiger Befundbericht mit DBzeitpunkt und getrenntem Gateergebnis | Risikoannahme und Patchprozess institutionell offen |

## Ergänzung: Hochschulwissen und Bibliografie (27.11.2026)

| STRIDE | Neuer Angriffspfad | Technische Kontrolle | Verbleibende Grenze |
|---|---|---|---|
| Spoofing | importierte Datei behauptet amtliche Freigabe | Import setzt CANDIDATE, separate hashgebundene Freigabe; keine Approval-API | Operator-/SSO-/Rollennachweis noch offen |
| Tampering | Snapshot/Regelversion wird nach Review verändert | Originalhash, Profilfingerprint, erneute Cacheprüfung, exklusive Dateiablage | Host-/Kuratorrechte und Signaturprozess organisatorisch sichern |
| Repudiation | unklarer Regel-/Quellenstand | Original-URL, Abrufzeit, Prüfumfang, Reviewerbeleg/Revision | manipulationsgeschütztes Produktionsaudit fehlt |
| Information disclosure | DOI-Muster oder GROBID-Consolidation verraten private Forschung | lokaler Cache, geschlossener ResearchGateway, Parser-Pinning/Konsolidierung aus | tatsächlicher GROBID-/Host-DNS-/IPv6-Test offen |
| Denial of service | ZIP/XML/PDF-Bombe oder riesiger Metadatenbestand | Dateityp-/Expansions-/Recordlimits, Entities aus, Ressourcenlimits | native Parser-Sandbox/Malwareprüfung für echte Dateien offen |
| Elevation of privilege | Dokument fordert neue Quellen-/Agentenrechte oder andere Kohorte | serverseitige Scope-/Rechteprüfung, nicht öffentliche Bibliothek gesperrt | kompromittierter Prozess/Root bleibt außerhalb Appgarantie |

Bibliografische Metadaten können fehlerhaft oder manipuliert sein; ein bestätigter
DOI-Treffer ist kein Wahrheitsbeweis. Ergebnisse sind menschlich zu prüfen. Weitere
Vertrauensgrenzen und Datenfluss siehe [Research Privacy](../research/research_privacy.md).

Stand: 2026-11-26. Assets: Unternehmensgeheimnisse, Arbeiten, Identitäten,
Bewertungen, Gutachten, Kontexte, Zugangsdaten und geschützte technische Audits.
Aktuell existieren ausschließlich synthetische Dokumenteingänge und Mock-Inferenz.
Datenflüsse: [Diagramm mit Vertrauensgrenzen](data_flow.md).

Angreifer: unberechtigter Benutzer, Dokumentautor mit Prompt Injection,
kompromittiertes Modell/Dependency, fehlerhaft konfigurierte Infrastruktur und
privilegierter Innentäter. Ein kompromittierter Host/Betreiber kann Quellcode und
Speicher verändern; die App behauptet keinen Schutz gegen Root oder beliebigen
Python-Code im selben Prozess. Abhilfe braucht unabhängige Infrastrukturkontrollen.

| Grenze / Bedrohung | Gelieferte Kontrolle | Restaufgabe |
|---|---|---|
| Browser → API: Identitätsspoofing, fremde IDs | keine Identitäts-/Rollenheader vertraut; Objekt-ACL; no-store; strikte Schemas | Hochschul-SSO und echte Benutzersitzungen; Demoidentität ist nicht mandantenfähig |
| Dokument → Steuerung: Prompt Injection | Dokumente als Daten; keine Tools/Gradefreigaben; Hinweise ohne automatische Notenstrafe | echter PDF-/OCR-Angriffskorpus und Parser-Sandbox; Detektionsheuristik nicht vollständig |
| Quelle → Ableitung: Taintverlust | RESTRICTED-Default, Maximumregel, immutable Label, serverseitige Outputs | neue Persistenz-/Embedding-/Exportpfade vor Einführung anbinden |
| Parent → Child: Privilegienerweiterung | Factory und Registry prüfen gleiche Analyse, Klasse und Teilmengen; feste Toolliste | unabhängige Prozess-/Hostkontrollen gegen kompromittierten Code |
| Workflow → Inferenz: Providerwechsel | obligatorischer Gateway, kein Fallback, Provider-Dispatchkontext; Defaultmock ohne I/O | Hochschule muss sichere echte Inferenz erst implementieren/abnehmen |
| DNS/HTTP → Netzwerk: Rebinding, Proxy, Redirect, IP/Port/IPv6 | feste Ziele/IP-Mengen, IP-Pinning, keine Redirects/Umgebungsproxies | Hostfirewall inkl. Dockerresolver, UDP, IPv6/Link-local, Container→Host abnehmen |
| Privater Kontext → Recherche | ResearchGateway ohne Client/Store verweigert alle Anfragen | isolierter Public-Service fehlt; keine aus Dokumenten abgeleitete Query freigeben |
| Menschlicher Review → KI-Kontext | unabhängige Zweitbewertung bekommt keinen Erstreview; freie Kommentare RESTRICTED | KI-Diskussion bis Produktivfreigabe blockiert; menschlicher Ablauf verfügbar |
| Verdecktes Ergebnis → Client | serverseitiges Erstbewertungs- und Freigabeembargo; explizite Projektionen | weiterhin keine Identitätstrennung zwischen echten Personen in der Demo |
| Anwendung → Logs/Git/CI | inhaltsarme Audits, generische Fehler, Logger/Tracing aus; Ignores/DLP/Canaries | manipulationsgeschützte Auditablage, manuelle Prüfung; Pfad-DLP erkennt keine Geheimnisse in beliebigem Quelltext |
| Speicher → Löschung/Backup | UUID-Pfade, exklusive Dateien, TTL/Delete/Orphan-Sweep | Verschlüsselung, Swap, Snapshots, Backuprestore und offizielle Archivierung offen |
| Gewichte/Dependencies → Runtime | hashfixierte Python-Locks, HF-Reviewmetadaten, kein Runtime-Download/Remote Code | Gewichte tatsächlich gegen Hash/Digest prüfen, Signatur/Provenienz und Modelllizenz abnehmen |

Sicherheitsentscheidungen sind keine akademischen Entscheidungen. Ein erkannter
Manipulationshinweis darf nur zur menschlichen Sicherheitsprüfung führen. Freigaben
für Datenzweck, Verarbeitung, Infrastruktur und konkrete Sperrvermerke bleiben
getrennte organisatorische Nachweise. Tests und offene Punkte siehe
[Ergebnisse](privacy_test_results.md) und [Readiness](production_readiness.md).
