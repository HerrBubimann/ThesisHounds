# ADR 008: Ollama beibehalten, Magnitude nach Laufzeitnachweis erneut prüfen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Entscheidungshistorie: Datum, Annahmescope und damalige Alternativen bleiben erhalten. Die aktuellen Änderungen integrieren Kriterien, Oberfläche und Evaluation in dieselben bestehenden Vertrauensgrenzen.
<!-- /documentation-review -->

Status: **angenommen für den Entwicklungsstand**, 29.11.2026.
Historischer Entscheidungsstand: Zurückstellung der technischen Integration durch
[ADR 010](010-magnitude-public-pilot.md) ersetzt. Keine Produktionsfreigabe.

## Kontext

ThesisHounds besitzt einen policygesteuerten LLM-Gateway, einen Ollama-Adapter,
eine Artefakt-/Modellregistry, empirisches Routing und ein synthetisches
Evaluation Lab. Der Standardbetrieb ist ein Mock; reale lokale Pilotinferenz
verlangt explizite Freigaben. Ollama ist für die DHBW Mosbach vorgesehen.

Magnitude bietet offiziell lokale Inferenz und Docker. Die Quellcodeprüfung
belegt JSON-Schemafunktionalität mit Best-effort-Constraints sowie eine neue
Cachepartitionierung. Sie ersetzt keine Prüfung der Anwendungsschemas,
konkurrierender Reviews, Löschung, ausgehender Verbindungen oder geeigneter
Modellartefakte. Auf dem Arbeitsrechner stehen weder ein auffindbares Magnitude
noch ein erreichbarer Docker-Daemon für diese Abnahme bereit. Ein empirischer
Vorteil und wissenschaftliche Qualitätsgleichheit sind nicht nachgewiesen.

## Entscheidung

1. Ollama bleibt vorgesehener Standard. Vorhandene Provider-, Gateway-,
   Policy-, Pilot- und Produktionsgrenzen bleiben bestehen.
2. Keine aktivierbare Magnitude-Providerimplementierung und keine ungetestete
   Compose-Datei in diesem Stand. Eine dokumentierte OpenAI-kompatible API genügt
   nicht als Nachweis einer sicheren, sinnvollen Gesamtintegration.
3. Metadaten unterscheiden Hersteller, Artefakt und konfigurierte Engine.
   Die optionale Registry-Engineversion ist keine beobachtete Version und keine
   Freigabe. Status und Model Center zeigen Mocksubstitution, fehlende Messungen
   und den experimentellen, nicht freigegebenen Magnitude-Status.
4. Vorhandene Benchmarkberichte werden um nachvollziehbare Engine-/Digestherkunft
   und Prefillrate ergänzt. Unbekannte Werte bleiben leer. Keine künstlichen
   Messwerte, Capability-Promotion oder neue Routingheuristik.
5. Sicherheitsregressionen schützen vor Freischaltung durch Metadaten,
   Providerlisten, lokale URLs oder Cloud-Proxy-Pfade. CI-Gate und Mindestcoverage
   80 Prozent bleiben unverändert.

## Wiederaufnahmebedingungen

Ein freigegebener lokaler Versuch muss gepinnte Engine-/Containeridentität und
lizenz-/sicherheitsgeprüfte Modellartefakte verwenden. Auf diesem Stand sind
Discovery/Identität, Anwendungsschemas, Streaming/Usage, Timeouts/Fehler,
kontrolliertes Laden/Entladen, Netzwerkeinschränkung, Cachetrennung und
State-/Loglöschung praktisch nachzuweisen. Dann ist ein optionaler Adapter über
`LLMProvider` und `LLMGateway` sinnvoll. Neue Endpunktfreigaben erfolgen
serverseitig mit expliziten Host-/IP-/Port-/Pfadgrenzen innerhalb derselben lokalen
Vertrauenszone. Externe Fallbacks und Downloads im Review bleiben ausgeschlossen.

Erst nach einem gepaarten Artefakt-/Hardwarevergleich mit fachlich bestätigten
Referenzurteilen darf eine optionale Routerpräferenz diskutiert werden. Eine
höhere Tokengeschwindigkeit allein reicht nicht. Der Wechsel der Engine stellt
keine unabhängige Gegenprüfung durch einen anderen Modellhersteller dar.

## Folgen und Alternativen

Die Architektur bleibt erweiterbar, ohne eine neue Inferenzlaufzeit neben dem
Gateway einzuführen. Der sofortige Magnitude-Einsatz wird bewusst nicht erreicht;
Laufzeit- und institutionelle Nachweise sind offene Arbeit. Ein automatischer
Ersatz Ollamas oder ein generischer OpenAI-Client ohne geprüfte Zielgrenzen wurde
verworfen, weil beide die geforderte Evidenz-/Autorisierungsbindung verlieren.
Ein isolierter synthetischer Laborversuch ist der nächste vertretbare Schritt,
sobald geeignete Infrastruktur und geprüfte Artefakte vorliegen.

Details: [Machbarkeit](../infrastructure/magnitude.md),
[Versuchsprotokoll](../evaluation/inference_engine_comparison.md),
[Security Review](../security/magnitude_security_review.md).
