# Tatsächlich ausgeführte Validierung

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](project_status.md) · [Aktuelle Prüfnachweise](validation.md).
> Diese Seite führt datierte tatsächlich ausgeführte Prüfungen. Ein früherer grüner Lauf gilt nicht automatisch für neue Änderungen; Linux-Skips und fehlende reale Inferenz bleiben sichtbar.
<!-- /documentation-review -->

## Use-Case-Verbesserungen und vollständiger Dokumentationsabgleich, 10.12.2026

Abschließender vollständiger Lauf mit Python 3.12.6 auf Windows und `-W error`:
**1471 bestanden, 0 Fehler/Fehlschläge, 7 Linux-spezifische Skips**, 209,67 s.
Kombinierte Zeilen-/Branch-Coverage **85,3628 %**; Mindestgrenze weiterhin 80 %.
Die sieben Prozessgruppen-/Porttests benötigen Linux. Remote-CI und Zielhostabnahme
wurden nicht ausgeführt. Der bestehende Code-Quality-Job führt zusätzlich die lokale
Dokumentationsprüfung aus; das verpflichtende `thesishounds-ci-gate` bleibt erhalten.

```powershell
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -W error --cov --cov-report=json:reports/use-case-improvements-2026-12-10/coverage-final.json --cov-report= --junitxml=reports/use-case-improvements-2026-12-10/junit-final.xml --tb=short
.venv/Scripts/python.exe infrastructure/scripts/check_documentation.py
```

Der Prozess-PATH enthielt die vorhandene Git-Installation. Pytest lief wegen der
Windows-Temprechte außerhalb der Sandbox. Ein erster Gesamtlauf hatte 1470 bestandene
Tests und einen fehlerhaft dimensionierten Testfall: Der vermeintlich übergroße Kontext
war noch unter der Grenze. Nach Korrektur der synthetischen Testdaten bestanden
21 gezielte Tests und anschließend der oben genannte vollständige Wiederholungslauf.

Die neuen Fälle prüfen die sichere Kriterienansicht vor KI-/Humanbewertung, unveränderte
Freigabe-/Integritätsgrenzen, einmalige Kontextvalidierung pro Review, ankerfreie
Projektionen, übergroße Freigaben, sichere Labfehler ohne Modellaufrufe und widersprüchliche
Beurteilbarkeitsangaben. Streamlit-AppTests prüfen Entwurfswiederherstellung einschließlich
Referenzen/Beurteilbarkeit sowie die zuschaltbare Ansicht ohne vorzeitige KI-Abfragen.
Dokumentationsprüfertests umfassen Unicodepfade, Abschnittsanker, Wiederholungsüberschriften,
Beispiele, Referenzlinks, Repositorygrenzen und fehlendes Inventar.

Ruff/Lint und Formatprüfung (**311 Python-Dateien**), compileall, `pip check`, Bandit
mit Medium-/Medium-Grenze, indizierter Repository-Datenschutzscan und Scan der neuen
Prüfartefakte auf synthetische Leak-Canaries bestanden. Bandit: keine Scannerfehler
oder Medium-/High-Funde; vorhandene Kommentarwarnungen bleiben sichtbar.
Alle **152 vorhandenen projektverwalteten Markdown-Dateien** wurden aktualisiert,
[Wegweiser](README.md) und [Projektstand](project_status.md) ergänzt. Die automatische
Prüfung umfasst **154 Dateien und 995 lokale Links ohne Fehler**. Sie ersetzt keine
neue externe Quellen-, Rechts- oder Diagrammprüfung. Historische Nachweise behalten
ihre ursprünglichen Zahlen und Zeitpunkte.

Eigenständiger Mockvergleich A/B/D mit jeweils zwei Wiederholungen: **6 vollständige
Läufe, 16 Modellaufrufe**, Precision/Recall ohne Expertenreferenzen korrekt leer.
Keine reale Inferenz, GPU-/Durchsatzmessung oder Experten-Nutzenstudie; aus eingesparten
Kontextvalidierungen folgt kein belegter Modellgeschwindigkeitsgewinn. Keine neuen
Modellgewichte, Frameworkabhängigkeiten oder externen Dienste.

Lokale Belege: `reports/use-case-improvements-2026-12-10/` mit `junit-final.xml`,
`coverage-final.json`, `bandit.json`, `documentation-final.json`,
`markdown-review-manifest.json`, `mock-core-comparison/evaluation.json` und
`final-summary.json`. Diese Metadaten und synthetischen Testberichte sind keine
Produktions- oder Hochschulfreigabe.

## Professoren-Brainstorming und akademische Kalibrierung, 10.12.2026

Vollständiger Lauf mit `-W error`: **1462 bestanden, 0 fehlgeschlagen, 7 Linux-spezifische
Skips auf Windows**, 167,87 s. Kombinierte Zeilen-/Branch-Coverage **85,2623 %**;
die Mindestgrenze von 80 % und das verpflichtende CI-Gate bleiben unverändert.
Belege: `reports/professor-brainstorming-2026-12-10/junit-final.xml`, `coverage-final.json`
und `final-summary.json`. Die historischen Testzahlen darunter sind frühere Stände.

Arbeitsunabhängige Kriterienvorbereitung, freigegebene versionierte PUBLIC-Erwartungen,
Kontext-/Kataloghashbindung, ergänzte Content-/Flowaspekte und das eingebettete
Human-First-E2E wurden synthetisch geprüft. Das Lab trennt Katalog-/RubiSCoT-/Ankerbedingungen
und sperrt fehlende Freigaben sowie Kalibrierungs-/Testlecks. Mehrgutachter- und
Komplementaritätsverträge erzeugen keine menschlichen Bewertungen aus Modellantworten.

Ruff/Lint, Formatprüfung (308 Python-Dateien), compileall, pip check, Bandit mit
Medium-/Medium-Grenze und Repository-Datenschutzscan bestanden. Neue Prüfartefakte auf
synthetische Leak-Canaries geprüft. Bandit meldete vorhandene Kommentarwarnungen,
keine Scannerfehler oder Medium-/High-Funde. Git musste dem Prozess-PATH hinzugefügt
werden. Pytest lief wegen Windows-Temprechten außerhalb der Sandbox; ein vorangehender
Vollversuch mit vier Fehlern wurde korrigiert und vollständig wiederholt.

Eigenständiger Mock-Lab-Lauf: A/B/D, jeweils zwei Wiederholungen, sechs vollständige Läufe,
16 Modellaufrufe. Fachliche Precision/Recall bleiben ohne Expertenreferenzen leer.
**Keine reale Inferenz, keine unabhängigen Expertenanker, keine wissenschaftlichen
Nutzen-/Stabilitätsresultate, kein Docling-Vergleich und keine Produktionsfreigabe.**
Sieben Linux-Prozessgruppen-/Porttests benötigen eine Linux-Ausführung; Remote-CI und
Zielhostabnahme wurden nicht durchgeführt. Keine Fremdframeworkpakete oder Modellgewichte
installiert. Vollständiger [Abgleich und Grenzen](requirements/professor_brainstorming_traceability.md),
[Literaturprüfung](research/literature_review.md), [Frameworkauswahl](research/framework_comparison.md)
und [Security Review](security/external_framework_review.md).

## Optionaler Magnitude-PUBLIC-Pilot vom 29.11.2026

Magnitude 0.3.8 ist als optionaler Provider im bestehenden Gateway integriert.
Explizite PUBLIC-/Profil-/Modellbindung, geprüfte einzelne GGUF-Datei, begrenzte
lokale Pfade mit DNS-Pinning, JSON-Schema/SSE, konservative Usagebudgets und ein
residenter Modellaufruf gleichzeitig gelten auch für diesen Adapter. Der
eigenständige CPU-Stack benötigt einen geprüften offiziellen Imagedigest und eine
saubere vorab erzeugte Seedkonfiguration. Model Center und Benchmark unterscheiden
konfigurierte Engine, unbekannte beobachtete Version und ausschließlich lokal
geprüften GGUF-Digest. Ohne passende Engineversion wird alte Routerevidenz nicht
übernommen; eine neue Enginepräferenz wird nicht erzeugt.

Vollständiger Lauf mit `-W error`: **1297 Tests bestanden**, keine Fehlschläge,
keine Skips und keine Warnungen, **201,14 s**. Kombinierte Zeilen-/Branch-Coverage:
**87,39 %**, Mindestgrenze weiterhin 80 %.
Beleg: `reports/magnitude-coverage.json`.
Die 83 zusätzlichen Fälle prüfen HTTP-/SSE-Vertrag, fragmentierte Streams,
Trunkierung und Tools, ungültige Schemas/Usage, HTTP-Fehler und Redirects,
Timeout/Verbindungsabbruch/Cancel mit freigegebenen Gatewayplätzen, Artefaktänderung,
Policy-/Modusgrenzen, Loopback und DNS-Rebinding, parallele Aufrufisolation bei
serieller Inferenz, API-Status, Benchmarkmetadaten und enginegebundene Routerevidenz.
Der vollständige PDF-/Human-First-/Beleg-/Freigabe-/Finalisierungsablauf läuft über
den tatsächlichen Magnitude-Adapter mit ausdrücklich kontrolliertem HTTP.

Ruff, Formatprüfung (411 Python-Dateien), Syntaxprüfung, `pip check`, Bandit mit
Medium-/Medium-Grenze und Artefakt-Datenschutzscan bestanden. Alle **neun** Compose-
Varianten wurden statisch gerendert und geprüft; die Magnitude-Mutationsfälle
verwerfen unter anderem ungepinnte Images, veröffentlichte Ports, zusätzliche
Rechte, beschreibbare Mounts, offene Netze und persistente Scratchkonfiguration.
Bandits Treffer auf den rein statischen Vergleich des Container-Mountziels wurde
gezielt begründet markiert; vorhandene Scanner-Kommentarwarnungen bleiben bestehen.
Tests und Bandit liefen wegen Windows-Temp-/Plugin-Cache-Rechten außerhalb der Sandbox.
Markdownstruktur und 156 lokale Dateilinks in 14 betroffenen Dokumenten geprüft;
Mermaid-Diagramme wurden nicht grafisch gerendert.

Keine neuen Abhängigkeiten, Modellgewichte oder Container heruntergeladen.
`docker version` erreicht die Docker-Desktop-Linux-Engine-Pipe nicht. Ein tatsächlicher
Magnitude-Containerstart, Anwendungsschemas gegen echte Gewichte, GPU-/Ressourcen-,
Cache-/Lösch- und Engine-Egressabnahmen bleiben offen. Dieser Softwaretest ist keine
Performance-, Fachqualitäts-, Hochschul- oder Produktionsfreigabe.
[Betriebsanleitung](infrastructure/magnitude.md) ·
[Security Review](security/magnitude_security_review.md) ·
[ADR 010](decisions/010-magnitude-public-pilot.md).

## Versionskonflikte, getrennte UI-Aktualisierung und Ablaufanzeige vom 29.11.2026

Entscheidungs- und Notizänderungen prüfen die vom Formular gelesene Revision je
Kriterium beziehungsweise Notiz-ID vor dem synchronen Anhängen einer neuen Version.
Veraltete Änderungen erhalten `REVIEW_REVISION_CONFLICT`, ohne Historienänderungen.
Die Oberfläche bewahrt den Entwurf und übernimmt eine neuere Vergleichsbasis nur
nach ausdrücklichem Abgleich. Die rein menschliche Begutachtung verwendet dieselbe
Prüfung und einen geschützten Leseendpunkt für die Entscheidungsvergangenheit.

Dokumenttext, PDF-Vorschau und Befundfilter laufen in getrennten Fragmenten mit
frischen Backend-Prüfungen bei ihren jeweiligen Abrufen. Die Fortschrittsberechnung
baut ihre Befund- und Feedbackindizes einmal je Anfrage auf. Der Fallstatus liefert
das bisherige Aufbewahrungsende als `expires_at`; die lokale Restzeitanzeige warnt
in den letzten fünf Minuten und verlängert die Frist nicht.

Vollständiger Lauf mit `-W error`: **1214 Tests bestanden**, keine Fehlschläge,
keine Skips und keine Warnungen, **171,36 s**. Kombinierte Zeilen-/Branch-Coverage:
**87,56 %**, Mindestgrenze weiterhin 80 %.
Beleg: `reports/review-round2-coverage.json`.
Die 33 zusätzlichen Tests prüfen konkurrierende Änderungen, Formularzustände in
zwei Tabs, ausdrücklich bestätigten Versionsabgleich, strikte Revisionseingaben,
geschützte Entscheidungsabfragen, unveränderte Ablaufgrenzen, Feedbackzählung
einschließlich Supplemental-Befunden und sechs echte Fragment-Neuläufe mit
selektiven API-Abrufen sowie verweigertem Zugriff.

Ruff, Formatprüfung (405 Python-Dateien), Syntaxprüfung, `pip check`, Bandit mit
Medium-/Medium-Grenze und Artefakt-Datenschutzscan bestanden. Tests und Bandit
liefen wegen der bekannten Windows-Temp-/Plugin-Cache-Rechte außerhalb der Sandbox.
Keine neuen Abhängigkeiten oder realen Modell-/GPU-/Containerabnahmen.

## API-Dateizugriffe, Gutachteraktivitäten und Fehlerverträge vom 29.11.2026

Pilotdateien werden bei HTTP-Anlage, Katalogabfrage und Original-PDF-Abruf in
Hintergrundthreads geladen. Die Vorschau liest die PDF einmal und liefert genau
die geprüften Bytes aus. Nach dem Laden werden Zugriff und Dokumentbindung erneut
geprüft; die Anlage prüft Kapazität und Katalog erneut. Notizen und Zeitmessung
liegen in einem eigenen Modul, mit gemeinsamen Helfern für Sitzungsabschluss und
Zeitübersicht. Entscheidungen, Notizen, Sitzungen und Prüfbündel haben benannte
interne Datentypen. Fachliche API-Fehlercodes wählen nur bei passendem HTTP-Status
einen fest erlaubten Hinweis im Frontend aus.

Vollständiger Lauf mit `-W error`: **1181 Tests bestanden**, keine Fehlschläge,
keine Skips und keine Warnungen, **163,78 s**. Kombinierte Zeilen-/Branch-Coverage:
**87,32 %**, bei unveränderter Mindestgrenze von 80 %.
Beleg: `reports/improvements-coverage.json`.
Die 34 zusätzlichen Tests betreffen parallele Dateizugriffe, einmaliges PDF-Lesen,
Zugriffsentzug/Dokumentänderung/Löschung während eines Abrufs, Kapazitätsprüfung
nach dem Laden, Fehlercodes und datenschutzgerechte UI-Texte sowie die erneute
Validierung direkt übergebener Gutachteraktionen vor Änderungen an der Historie.

Ruff, Formatprüfung (399 Python-Dateien), Syntaxprüfung, `pip check`, Bandit
mit Medium-/Medium-Grenze und Artefakt-Datenschutzscan bestanden. Bandit musste
wegen blockierter temporärer Dateien seines Windows-Plugin-Caches außerhalb
der Sandbox laufen. Keine neuen Abhängigkeiten oder Abnahmen
realer Modell-/GPU-/Containerläufe.

## Abschluss der Workflow-Refaktorierung vom 29.11.2026

Die verbliebenen Punkte wurden bearbeitet: Falldaten, Integritäts-/Historienlogik
und freigegebene Vergleichs-, Arbeitsbereichs-, Beleg- und Provenienzansichten
sind eigene Module. Der Workflow umfasst jetzt 969 statt zuvor 1325 Zeilen.
Alle JSON-Endpunkte unter `/api/v1/assessments` deklarieren Antwortmodelle;
die Original-PDF ist als binäre Antwort spezifiziert. Nicht zuordenbare
YAML-Quelldaten bleiben in der menschlichen Importvorschau erhalten, einschließlich
Datum, Menge und numerischen Schlüsseln; sie werden nicht zu Bewertungen.

Die bisherigen Pydantic-Warnungen sind behoben: Dokumentexporte normalisieren
auch ungeprüft kopierte Klassifizierungen und verwenden bei unbekannten Werten
RESTRICTED. Die Sperrvermerkprüfung untersucht Unicode-Formatzeichen einmal je
unterschiedlichem Zeichen. Sie prüft weiterhin jeden aktuellen Dokumentstand;
kein Prüfergebnis wird zwischen Anfragen zwischengespeichert.

Vollständiger Lauf mit `-W error`: **1147 Tests bestanden**, 0 Fehler, 0 Fehlschläge,
0 Skips, **keine Warnungen**, **133,24 s**; kombinierte Zeilen-/Branch-Coverage
**87,19 %** (Minimum 80 %). Die 18 zusätzlichen Tests betreffen Antwortverträge,
private Fehlerantworten, YAML-Kompatibilität, Klassifizierungsserialisierung,
alle Unicode-Formatzeichen, erneute Dokumentprüfung und den Benchmark-CLI.
Die drei Vertragstests wurden anschließend auch mit der abschließenden
Erweiterung auf numerische YAML-Schlüssel erfolgreich ausgeführt.
Belege: `reports/junit-review-completion.xml`,
`reports/coverage-review-completion.json`.

Die reale Status-API wurde vor und nach der Optimierung mit 100, 500 und 1000
synthetischen Seiten gemessen: je Phase zehn sequenzielle Anfragen nach zwei
Aufwärmaufrufen, null Modellaufrufe. Bei 1000 freigegebenen Seiten sank der Median
von **374,3 auf 175,9 ms**, P95 von **411,5 auf 192,5 ms**. Die vollständige Tabelle,
einschließlich des P95-Ausreißers bei 100 Seiten unter Embargo, und die
Reproduktionsanleitung stehen in [Evaluation](evaluation.md#statuslatenz-bei-großen-synthetischen-dokumenten).
Die Messung verwendet den In-Process-HTTP-Testserver und ist keine Produktions-SLA.
Rohbelege: `reports/status-benchmark-before.json`, `reports/status-benchmark-after.json`.

Ruff, Formatprüfung (395 Python-Dateien), Syntaxprüfung, `pip check` und Bandit
mit Medium-/Medium-Grenze bestanden. Keine neuen Docker-/GPU-Abnahmen oder
Remote-CI-Läufe; keine neuen Abhängigkeiten.

## Workflow-Refactoring und Fehlerdiagnose vom 29.11.2026

Statusprojektion, Gutachtenerstellung und gemeinsame Feedbackaufbereitung wurden
aus dem Assessment-Workflow ausgelagert. Typisierte Phasen, geprüfte
KI-Zustandsübergänge und Pydantic-Antwortmodelle ergänzen die bestehenden
serverseitigen Freigaben. Fehler erhalten ausschließlich feste Codes und
zufällige Referenz-IDs; das Frontend zeigt die passende Ursache an. Der Abschluss
erzeugt den Bericht einmal und hasht exakt den zurückgegebenen Text.
Dokument-/Kataloghashes werden nur innerhalb einer synchronen Integritätsprüfung
wiederverwendet, nicht zwischen Anfragen.

Abschließender Gesamtlauf: **1129 Tests bestanden**, 0 Fehler, 0 Fehlschläge,
0 Skips in **164,77 s**; kombinierte Zeilen-/Branch-Coverage **86,76 %**
(Minimum weiterhin 80 %). Zwei bekannte Pydantic-Serialisierungswarnungen aus
`test_security_review.py` bleiben bestehen. 34 neue Tests betreffen ungültige
Zustandswechsel, unveränderte Entwürfe, den finalen Texthash, erneute
Integritätsprüfungen nach Dokumentänderungen, private Fehlerdiagnosen und deren
Anzeige im Streamlit-Arbeitsbereich. Alle Modelle sind gemockt und alle Daten
synthetisch.

Ruff, Formatprüfung (383 Python-Dateien), Syntaxprüfung, `pip check` und Bandit
mit Medium-/Medium-Grenze bestanden. Die Pfad-DLP-Regel ergab beim direkten Lesen
des unveränderten Git-Index 0 verbotene Pfade; Git war nicht im Ausführungspfad
verfügbar. Whitespaceprüfung der geänderten Zeilen bestanden. Belege:
`reports/junit-review-improvements.xml`,
`reports/coverage-review-improvements.json`.
Keine neuen Docker-/GPU-Abnahmen oder Remote-CI-Läufe.

## Dokumentationsabgleich vom 29.11.2026

Alle 135 Projekt-Markdown-Dateien (ohne `.venv`, `.runtime`, `reports` und Caches)
wurden gegen den aktuellen Arbeitsstand einschließlich der noch nicht committeten
vLLM-Integration abgeglichen. Ein lokales Skript prüfte relative Links, Anker,
in Backticks genannte Repository-Pfade, Dateinamen, YAML-/Codeschlüssel und
`/api/v1`-Pfade gegen Code und Konfiguration. Ergebnis: keine defekten Links oder
Anker; verbleibende Treffer sind bewusste Hinweise auf nicht vorhandene historische
Verzeichnisse (`docs/audit/`, `docs/remediation/`), erzeugte Reportdateien oder
Upstream-Begriffe. Strukturprüfung der geänderten Dateien (Codeblöcke, Tabellen,
Überschriftenebenen, Leerzeilen, Whitespace) und `git diff --check` bestanden.
Ein Markdown-Linter ist im Repository nicht konfiguriert und lokal nicht installiert.
Dieser Abgleich selbst änderte weder Tests noch Code noch Konfiguration.

## Frontend-Korrektur der Engine-Anzeige vom 29.11.2026

Behoben: Sidebar und Fallansicht erkennen neben `LOCAL_OLLAMA_PILOT` jetzt auch
`LOCAL_VLLM_PILOT` (vorher „Mock-Inferenz“ bzw. Mocktext im vLLM-Pilot); die
502-/503-Meldungen des Frontendclients sind engine-neutral; ein Zeichensatzfehler
in der Fallansicht ist korrigiert. Fünf neue parametrisierte Regressionstests in
`tests/integration/test_frontend.py`.

Gesamtlauf danach: **1095 Tests bestanden**, 0 Fehlschläge, 0 Skips, 2 bekannte
Pydantic-Serialisierungswarnungen, **136,77 s**; kombinierte Coverage **86,52 %**
(Minimum 80 %). Ruff und Formatprüfung (374 Dateien) bestanden. Kein neuer
Docker-, Bandit-, Dependency- oder Remote-CI-Lauf.

## Optionale vLLM-Integration vom 29.11.2026

Abschließender Gesamtlauf: **1090 Tests, 0 Fehler, 0 Fehlschläge, 0 Skips** in
**133,68 s**; kombinierte Zeilen-/Branch-Coverage **86,51 %**. Das Minimum bleibt
80 Prozent, der Required Check `thesishounds-ci-gate` und seine acht Pflichtjobs
bleiben erhalten. Zwei bestehende Pydantic-Serialisierungswarnungen aus
`test_security_review.py` betreffen als Strings gesetzte Klassifizierungs-Enums.
Belege: `reports/junit-vllm.xml`, `reports/coverage-vllm.xml`.

Die 64 zusätzlichen Tests gegenüber dem Magnitude-Stand betreffen Providerverträge,
die tatsächlichen Finding-/AgentSpec-Schemas, JSON/SSE/Usage, Schemawiederholungen
unter gemeinsamem Budget, Gesamtdeadline und Streamcancel, Manifeständerungen,
Endpunkt-/DNS-Pins, Klassifizierung, parallele Kontexte, Queuegrenzen, Metrik-
Embargo, Offline-Provisioning und Hardwareinventur. Der vorhandene vollständige
PDF-Pilot bis zur menschlichen Finalisierung läuft zusätzlich durch den vLLM-
Adapter mit HTTP-Mock. Keine dieser Prüfungen verwendet echte Modellgewichte.

Im ersten erweiterten PDF-Pilottest schlug der vLLM-Fall fehl: im wissenschaftlichen
Review bestanden noch Ollama-feste Discovery-/Provenancezugriffe. Diese wurden auf
den vorhandenen Gateway umgestellt. Der Test und beide vollständigen Folgeläufe
bestanden; es gibt keinen verbleibenden Testfehlschlag. Fehlende echte Runtime-
prüfungen werden ausdrücklich nicht als bestandene oder übersprungene GPU-Tests gezählt.

Ruff, Formatprüfung, Syntaxprüfung, `pip check` und Artifact-Privacy bestanden.
Bandit prüfte **19.529 Codezeilen**, **0 Scanfehler**, **0 blockierende MEDIUM-/
MEDIUM-Confidence-Befunde**; Beleg `reports/bandit-vllm.json`. Es gibt keinen neuen
Dependency-Audit oder vLLM-Imagescan; Locks blieben unverändert. Git war auf dem
Ausführungspfad nicht verfügbar, daher kein Git-Index-/Whitespacecheck. Die
geänderten Markdown-Dateien und ihre relativen Links wurden separat geprüft.

Die acht statischen Composevarianten bestehen einschließlich des optionalen
vLLM-Stacks. Geprüft sind unter anderem Image-Pin, GPU-Zuweisung, Rechte, interne
Netze, read-only Mounts, Logging- und Offlinekonfiguration. Das ist kein laufender
Container-/GPU-/Log-/Egressnachweis. Die offizielle vLLM-0.34.0-Imagemanifestabfrage
lieferte den dokumentierten Digest, ohne Layerdownload.

Die CLI-Mockmatrix mit angefragter Parallelität 1/2/4 bestand mit **33 gültigen
Fällen**, jeweils beobachtetem Dispatch-Peak **1** entsprechend der unveränderten
Standardkonfiguration. `reports/inference-mock-matrix.json` ist ausschließlich
MOCK; daraus werden keine realen Modell-/GPU-/Qualitätswerte abgeleitet.

Eine RTX 3080 mit 10 GB VRAM wurde inventarisiert. Der Docker-Daemon war nicht
erreichbar. Kein vLLM-Serverstart, kein Modell-/Image-Layerdownload, keine reale
Inferenz, kein GPU-Benchmark, keine Netzwerk-/Cacheabnahme und kein Remote-CI-Lauf
fanden statt. Modell- und Hochschulfreigaben fehlen.
[Betrieb und Reproduktionsbefehle](infrastructure/vllm.md),
[Security Review](security/vllm_security_review.md),
[Versuchsprotokoll](evaluation/vllm_performance.md),
[ADR 009](decisions/009-optional-vllm-serving.md).

## Magnitude-Machbarkeitsprüfung vom 29.11.2026

Die vollständige lokale Suite besteht mit **1026 Tests, 0 Fehlern, 0 Fehlschlägen
und 0 Skips** in **130,08 s**. Kombinierte Zeilen-/Branch-Coverage: **86,89 %**;
das Minimum bleibt **80 %**. Es gab zwei Pydantic-Serialisierungswarnungen in
`test_security_review.py` zu als Strings gesetzten Klassifizierungs-Enums.
`thesishounds-ci-gate` und die acht Pflichtjobs wurden nicht verändert.
Belege: `reports/junit-magnitude.xml` und `reports/coverage-magnitude.xml`.

Die 18 zusätzlichen Tests prüfen Engine-/Herstellermetadaten, Versionsvalidierung,
den schreibgeschützten Model-Center-Status und die Sperre nicht freigegebener
Magnitude-/Cloud-/Proxy-Dispatches. Die vorhandenen Messungstests prüfen zusätzlich
Prefillrate und die Trennung konfigurierter Engine, tatsächlichem Mock und
unbekannten Messwerten. Zuvor bestanden 58 gezielte Regressionen.

Ruff, Formatprüfung (354 Python-Dateien), Syntaxprüfung, `pip check`, alle sieben
statischen Composevarianten und das Artifact-Privacy-Gate bestanden. Relative
Links der vier neuen Dokumente wurden geprüft. Ein Git-Index-/Whitespacecheck war
wegen fehlendem Git auf dem Ausführungspfad nicht verfügbar. Kein vollständiger
Remote-CI-Lauf, neuer Imagebuild oder Dependency-/Imagescan wird behauptet.

Der dokumentierte CLI-Smoke mit Mock, 8192 Tokens und zwei angefragten Jobs
bestand mit **11 gültigen Fällen** und beobachtetem Dispatch-Peak **1**.
`reports/engine-mock.json` weist ausschließlich MOCK aus, ohne beobachtete
Engineversion oder behauptete Modellleistung. Ein vorheriger Versuch mit 4096
Tokens scheiterte bei allen Fällen an der konservativen Kontextreservierung
vor Dispatch (422); dies wird im Versuchsprotokoll ausdrücklich abgegrenzt.

Die offiziellen Magnitude-Quellen wurden geprüft; kein Modell wurde bezogen und
kein Magnitude-Provider freigeschaltet. Docker war als CLI vorhanden, der Daemon
war nicht erreichbar. Ein echter API-/GPU-/Egress-/Cache-/Qualitätsversuch fand
deshalb nicht statt. [Machbarkeit](infrastructure/magnitude.md),
[Versuchsprotokoll](evaluation/inference_engine_comparison.md),
[Security Review](security/magnitude_security_review.md) und
[ADR 008](decisions/008-inference-engine-selection.md) dokumentieren die Grenzen.

## Vorherige Nachweise

Nachweisstand: **28.11.2026, Europe/Berlin**. Die folgende Übersicht trennt
ausgeführte lokale Prüfungen, frühere Nachweise und offene Abnahmen. Auf die
abgeschlossene Markdown-Pflege folgte eine Implementierungsnachprüfung der
Gutachterwerkzeuge mit neuen lokalen Tests.

## Nachprüfung der Gutachterwerkzeuge

Die vollständige Suite besteht mit **956 Tests, 0 Fehlern, 0 Fehlschlägen und 0 Skips**.
Laufzeit: **100,79 s**; kombinierte Zeilen-/Branch-Coverage: **87,06 %**.
Das Coverage-Minimum bleibt **80 %**, `thesishounds-ci-gate` unverändert.
Die 16 zusätzlichen Regressionen prüfen insbesondere unvollständige Zahlen,
Negation/Unsicherheit, Originalkontext, unterschiedliche Befundperspektiven,
rechnerische Rückfragen und aggregierte Infrastrukturmetriken.

Lokale Belege: `reports/junit-reviewer-refinement.xml`,
`reports/coverage-reviewer-refinement.json` und
`reports/coverage-reviewer-refinement.xml`. Ruff lint und Formatprüfung
(221 Python-Dateien), `pip check`, die sieben statischen Composevarianten,
Git-Whitespace-Prüfung und Artifact-Privacy-Gate bestanden.
Bandit prüfte 17.755 Codezeilen in Backend, Frontend und Infrastruktur mit
**0 Befunden am MEDIUM-Severity-/MEDIUM-Confidence-Gate und 0 Scanfehlern**;
Beleg: `reports/bandit-reviewer-refinement.json`. Dependency-Locks blieben
unverändert; die früheren pip-audit-/Imagescanergebnisse wurden nicht neu erzeugt.

Ein separater Mock-Lab-Lauf enthält **33 Fälle**, drei Modellkonfigurationen
(Qwen/Mistral/Llama) und elf Capability-Dimensionen. Alle Antwortschemata waren
gültig. Bei zwei angefragten parallelen Jobs blieb der beobachtete Modelldispatch
wie konfiguriert bei eins. Beleg: `reports/reviewer-refinement-model-mock.json`.
Die neue Matrix hält unbekannte Modellmessungen auf `null`, mit Stichprobenzahl 0;
es wurden keine realen Gewichte, exakte TTFT oder fachliche Modellgüte vermessen.

Diese Nachprüfung enthält keine neuen Image-Builds, keine neue Container-/Browser-
oder Zielhostabnahme und keinen Remote-CI-Lauf. Die vorhandenen entsprechenden
Nachweise beziehen sich auf die vorherige Frontenditeration.
Änderungen und fachliche Grenzen: [Werkzeugbericht](evaluation/reviewer_productivity_results.md).

## Frontendnachweis vor der Werkzeugnachprüfung

Die Quellbasis entspricht Version 0.2.0. Der vorhandene JUnit-Bericht
`reports/junit-frontend.xml` weist **940 Tests, 0 Fehler, 0 Fehlschläge und 0 Skips**
aus; `reports/coverage-frontend.json` enthält **87,05 %** kombinierte Zeilen-/
Branch-Coverage. Host-Python: **3.12.6**; Docker/CI pinnen **3.12.16**.
Das unveränderte Coverage-Minimum beträgt **80 %**.

| Prüfung vom 28.11.2026 | Vorhandener Nachweis / Ergebnis |
|---|---|
| Gesamte pytest-Suite | 940 bestanden; Konsolenlauf 88,31 s; JUnit und Coverage unter `reports/` |
| Ruff, Format, compileall, pip check | bestanden; zuletzt für den Frontendstand protokolliert |
| Bandit / vier Hash-Locks | 0 blockierende MEDIUM-/MEDIUM-Befunde; pip-audit: 101 Pakete, 0 bekannte Schwachstellen |
| Gitleaks 8.30.1 | 13 Commits ohne Fund; zusätzlich 351 aktuelle Quell-/Konfigurations-/Dokumentationsdateien offline geprüft |
| DBLP-Fixture-False-Positives | zwei synthetische öffentliche Literatur-IDs punktuell erklärt, keine globalen Regeln geändert; 30 zugehörige Tests danach erneut bestanden |
| Compose-Konfiguration | 7 Varianten statisch geprüft: CPU, GPU, Provisioning, CI-Mock, University, GROBID, öffentlicher Sync |
| Dockerfile-Prüfung | BuildKit-Checks für Backend, Frontend und Ollama-Dockerfile bestanden |
| Tatsächliche Image-Builds | Backend und Frontend gebaut |
| Container-E2E | getrennter Mock-Stack gesund; bestehendes `ci_e2e.py` bis zur menschlichen Finalisierung bestanden; Testinstanz bereinigt |
| Trivy 0.76.2 | beide App-Images gescannt; bestehende Schwelle für behebbare HIGH-/CRITICAL-Befunde jeweils Exit 0 |
| Browserprüfung | Desktop 1440 px, Tablet 820 px, Mobilbreite 390 px; Navigation, Assistent, Reviewspalten und Fokus geprüft |
| Original-PDF-Viewer | generierte öffentliche Testdatei; tatsächlich gerenderter Canvas; nur lokaler Streamlit-Origin im aufgezeichneten Lauf |

**Alle Modellantworten dieser Nachweise sind MOCK/SYNTHETIC.**
Sie belegen Kontrollfluss, Schema-/Policy-/Budget-/Scopegrenzen und UI-Verhalten,
keine reale Modellgüte, exakte TTFT oder wissenschaftliche Wirksamkeit.

Vollständige Abgrenzung und Artefaktpfade:
[Frontend-Abnahme](frontend/limitations.md),
[Gutachterwerkzeug-Checkpoint](evaluation/reviewer_productivity_results.md).
Die Dateien unter `reports/` sind lokale generierte Nachweise und werden nicht
als dauerhaft verfügbare Repositoryartefakte vorausgesetzt.

## CI, Sicherheit und verbleibende Abnahme

Der Workflow enthält **acht Pflichtjobs plus `thesishounds-ci-gate`**.
`privacy-security` und dessen Berichte gehören dazu. Lokale Einzelprüfungen sind
kein erfolgreicher vollständiger GitHub-Lauf. Die Rulesetdatei und Anleitung sind
vorhanden; die aktuelle Remote-Aktivierung und ein Merge-Schutz-Abnahmetest sind
in dieser Dokumentationspflege nicht überprüft worden.

Beide zuletzt gescannten Debian-12.15-App-Images melden je 2 CRITICAL- und 95 HIGH-
Zuordnungen ohne verfügbaren Fix im ausgewerteten Scannerbestand. Dazu gehören
`CVE-2025-7458` / `libsqlite3-0` und `CVE-2023-45853` / `zlib1g`.
Die unveränderte CI-Schwelle besteht, ist aber keine Aussage zur Erreichbarkeit,
vollständigen Schwachstellenfreiheit oder Produktivfreigabe.
[Restrisiken](frontend/limitations.md#offene-imagebefunde).

Weiter offen:

- freigegebene Modellartefakte/Digests, positiver echter lokaler Modelllauf,
  Zielhardware, GPU-/VRAM-/Offline- und Modellpersistenznachweise;
- reale GROBID-/Encoder-/CSL-/LanguageTool-Abnahme, visuelle Extraktions-/OCRqualität
  und vollständige OS-Parserisolation für private Dokumente;
- genehmigter Detailkatalog, primäres Professorenfeedback, Expertenreferenzen und
  fachliche Nutzen-/Fairness-/Zeitersparnisstudie;
- Hochschulidentität, produktive Zuweisung, TLS-/Netz-/Speicher-/Backup-/Löschabnahme,
  geschütztes Audit und organisatorische Freigaben;
- vollständiger Remote-CI-Lauf einschließlich realem Ollama-Upstreamimage;
- umfassende Screenreader-/Zoom-/Barrierefreiheitsabnahme.

Die lokale Mock-Vorschau wurde als Projekt `thesishounds-frontend-preview` gestartet.
Das ist ein protokollierter Start, keine dauerhaft garantierte Laufzeitadresse.
Start/Stop und aktuelle Betriebsparameter stehen im [Setup](setup.md).

## Historische Prüfstände

Frühere Zahlen werden nicht als heutiger Gesamtnachweis ausgegeben.

| Historischer Stand | Ergebnis / Bericht |
|---|---|
| Foundation, 26.11.2026 | 154 Tests (75 Unit, 42 Integration, 37 Security), 85,1 % Coverage; damalige fehlende Engine-/Scannerabnahme ist überholt |
| Wissenschaftliches Engineering | [448 Tests](evaluation/results.md) |
| Security-Hardening | [568 Tests und damalige Imagebefunde](security/hardening_results.md) |
| Advanced Review | [627 Tests](evaluation/advanced_review_results.md) |
| Semantische Planung | [699 Tests](evaluation/semantic_planning_results.md) |
| Dokumentsicherheit | [737 Tests](evaluation/security_results.md) |
| Parallele Prüfungen | [878 Tests](evaluation/parallel_review_results.md) |
| Gutachterwerkzeuge vor UI-Umbau | [934 Tests](evaluation/reviewer_productivity_results.md) |

Die fehlenden historischen `docs/audit/`- und `docs/remediation/`-Dateien wurden
nicht rekonstruiert oder als neue Belege erfunden. Aktuelle Anleitungen und
Requirements stehen in [Setup](setup.md) und [Traceability](requirements/traceability.md).

## Dokumentationsprüfung vom 28.11.2026

Diese Dokumentationsänderung ist ausschließlich auf Markdown begrenzt. Projektcode,
Konfiguration, Tests, Dependency-Locks und bestehende individuelle Anweisungen
werden nicht verändert. Generierte Dateien, Laufzeitdaten, externe Abhängigkeiten,
Vendor-/Cacheverzeichnisse und Git-Metadaten sind nicht Teil der Dokumentpflege.

Die Prüfung umfasst **113 Markdown-Dateien** in allen relevanten Unterverzeichnissen:
**57 aktualisiert, 56 ohne Änderungsbedarf**. Die Zählung bezieht sich auf den
Dateistand zu Beginn dieser Dokumentationsaufgabe; bereits vorhandene
Benutzeränderungen zählen nicht als neu vorgenommene Änderungen.

### Inhaltliche Korrekturen

- Architektur, Technologien, Versionsangaben, Schnittstellen und Startbefehle
  wurden mit Quellcode, Konfiguration und vorhandenen Prüfarbelegen abgeglichen.
- DemoProvider, kontrollierter PUBLIC-Pilot und noch offene Produktionsfreigabe
  sind getrennt beschrieben. Die Basis-Compose-Datei übernimmt Pilotparameter
  nicht automatisch aus der Host-Konfiguration.
- Sechs parallele Fachprüfungen, acht implementierte Metadatenadapter,
  Gutachteroberfläche und menschlich freigegebene TXT-/Markdown-Exporte sind
  dokumentiert; geplante Funktionen werden als solche gekennzeichnet.
- CI-Jobstruktur, lokale Prüfskripte, aktuelle Sicherheitsbefunde und historische
  Teststände wurden berichtigt. Historische Ergebnisse und individuelle
  Anweisungen bleiben erhalten.
- Zehn Verweise auf fehlende historische Remediation-Dateien wurden korrigiert;
  überholte Pfadangaben, Sprungmarken und beschädigte Sonderzeichen wurden bereinigt.

### Abschließende Prüfungen

- Alle relevanten Markdown-Dateien wurden erneut geparst; relative Links,
  Sprungmarken und überprüfbare Projektpfade haben gültige Ziele.
- **56 Codeblöcke** wurden statisch geprüft, darunter JSON-/Python-Syntax
  und die dokumentierten Optionen von **16 Projekt-CLIs** anhand des Quellcodes.
  Diese Dokumentationsprüfung enthält keinen neuen Laufzeitnachweis.
- Ein vorhandener Markdown-Linter samt Konfiguration wurde nicht gefunden.
  Ersatzweise wurden Markdown-Parsing, Link-/Pfadprüfung, UTF-8 und
  Whitespace-Prüfungen ausgeführt.
- Der Git-Diff wurde kontrolliert. Die Whitespace-Prüfung berücksichtigt die
  vorhandenen Windows-Zeilenenden (`core.whitespace=cr-at-eol`).
  Ein Hashvergleich mit dem Aufgabenbeginn weist keine Änderungen außerhalb
  von Markdown nach. Es wurden keine Dokumentationsdateien neu angelegt oder gelöscht.
- Es wurde weder ein Git-Commit erstellt noch ein Git-Push ausgeführt.

### Offene oder nicht verifizierbare Punkte

Reale Modellqualität und Ressourcenmessungen, produktive Identitäten/SSO,
Freigaben für vertrauliche Dokumente, vollständige PDF-Isolation und
Barrierefreiheitsabnahme bleiben offen. Der aktuelle Remote-CI-/Ruleset-Zustand
und historische externe Quellen wurden nicht erneut unabhängig verifiziert.
Die konkreten Grenzen und vorhandenen lokalen Prüfarbelege stehen in den
vorangehenden Abschnitten dieses Dokuments.

Nicht-Markdown-Dateien wurden entsprechend dem Auftrag unverändert gelassen.
Zum damaligen Dokumentationsabschluss gehörte dazu ein historischer Remediation-Pfad
in `.env.example`. Er wurde im anschließenden Implementierungsauftrag korrigiert;
die Markdown-Verweise waren bereits hier bereinigt.

### Aktualisierte Dateien

- [Erklärungs.md](../Erklärungs.md)
- [README.md](../README.md)
- [docs/architecture.md](architecture.md)
- [docs/architecture/assessment_mvp.md](architecture/assessment_mvp.md)
- [docs/architecture/context_management.md](architecture/context_management.md)
- [docs/architecture/implementation_status.md](architecture/implementation_status.md)
- [docs/architecture/model_routing.md](architecture/model_routing.md)
- [docs/ci-cd.md](ci-cd.md)
- [docs/decisions/001-independent-assessment-mvp.md](decisions/001-independent-assessment-mvp.md)
- [docs/decisions/002-inference-and-research-boundaries.md](decisions/002-inference-and-research-boundaries.md)
- [docs/decisions/004-mandatory-coverage-and-adversarial-review.md](decisions/004-mandatory-coverage-and-adversarial-review.md)
- [docs/decisions/005-source-spans-and-offline-verification.md](decisions/005-source-spans-and-offline-verification.md)
- [docs/decisions/006-comparable-synthetic-experiments.md](decisions/006-comparable-synthetic-experiments.md)
- [docs/dhbw/source_versions.md](dhbw/source_versions.md)
- [docs/evaluation.md](evaluation.md)
- [docs/evaluation/advanced_review_results.md](evaluation/advanced_review_results.md)
- [docs/evaluation/automation_bias.md](evaluation/automation_bias.md)
- [docs/evaluation/benchmark_metrics.md](evaluation/benchmark_metrics.md)
- [docs/evaluation/experiment_design.md](evaluation/experiment_design.md)
- [docs/evaluation/limitations.md](evaluation/limitations.md)
- [docs/evaluation/model_benchmarks.md](evaluation/model_benchmarks.md)
- [docs/evaluation/mosbach_results.md](evaluation/mosbach_results.md)
- [docs/evaluation/parallel_review_results.md](evaluation/parallel_review_results.md)
- [docs/evaluation/performance.md](evaluation/performance.md)
- [docs/evaluation/public_research_results.md](evaluation/public_research_results.md)
- [docs/evaluation/results.md](evaluation/results.md)
- [docs/evaluation/scientific_reasoning_results.md](evaluation/scientific_reasoning_results.md)
- [docs/evaluation/security_evaluation.md](evaluation/security_evaluation.md)
- [docs/evaluation/security_results.md](evaluation/security_results.md)
- [docs/evaluation/semantic_planning_results.md](evaluation/semantic_planning_results.md)
- [docs/evaluation/test_cases.md](evaluation/test_cases.md)
- [docs/requirements/traceability.md](requirements/traceability.md)
- [docs/research/citation_verification.md](research/citation_verification.md)
- [docs/research/existing_solutions.md](research/existing_solutions.md)
- [docs/research/free_api_providers.md](research/free_api_providers.md)
- [docs/research/local_scientific_infrastructure.md](research/local_scientific_infrastructure.md)
- [docs/research/model_evaluation.md](research/model_evaluation.md)
- [docs/research/parallel_scientific_checks.md](research/parallel_scientific_checks.md)
- [docs/research/research_privacy.md](research/research_privacy.md)
- [docs/research/state_of_the_art.md](research/state_of_the_art.md)
- [docs/security.md](security.md)
- [docs/security/data_classification.md](security/data_classification.md)
- [docs/security/data_flow.md](security/data_flow.md)
- [docs/security/data_processing_overview.md](security/data_processing_overview.md)
- [docs/security/gap_analysis.md](security/gap_analysis.md)
- [docs/security/hardening_results.md](security/hardening_results.md)
- [docs/security/network_isolation.md](security/network_isolation.md)
- [docs/security/pdf_security.md](security/pdf_security.md)
- [docs/security/privacy_architecture.md](security/privacy_architecture.md)
- [docs/security/privacy_test_results.md](security/privacy_test_results.md)
- [docs/security/production_readiness.md](security/production_readiness.md)
- [docs/security/risk_register.md](security/risk_register.md)
- [docs/security/sperrvermerk_policy.md](security/sperrvermerk_policy.md)
- [docs/security/toms_draft.md](security/toms_draft.md)
- [docs/setup.md](setup.md)
- [docs/stakeholders/open_questions.md](stakeholders/open_questions.md)
- [docs/validation.md](validation.md)
