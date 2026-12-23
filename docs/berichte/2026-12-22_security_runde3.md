> **Zweck:** Entscheidungsübersicht nach der dritten Security-Runde für ThesisHounds.
> **Status:** `OFFEN` — nicht normativ. [IST und Nachweise](../status_und_validierung.md) · [Entscheidungen](../entscheidungen_und_offene_fragen.md) · [Schutzgrenzen](../sicherheit_und_datenschutz.md).

# Security-Runde 3 · 22.12.2026

## 1. Verifizierte Pfade

Basis `ffd5c12` plus Arbeitsbaum. Sechs Fachrollen (Security-Architektur, AppSec, Gates, Frontend, PDF, Audit) lieferten vor der Umsetzung ein unabhängiges Ergebnis. Test- und erste Red-Team-Rolle brachen am Nutzungslimit ab. Ihre Zwischenergebnisse sind ausgewertet. Ein zweites Red Team und ein Adversarial Reviewer prüften den umgesetzten Stand mit ausführbaren Proben. Die danach ergänzten Korrekturen aus §3 sind durch Regressionstests belegt, aber nicht erneut von einer unabhängigen Rolle geprüft.

| CODE PATH | TEST PATH | BENCHMARK PATH | DOCUMENTED PATH |
|---|---|---|---|
| PDF → Worker → pypdf-Visitor → Seitenwarnung → Übernahme 409. Gespeicherte Pilotregistrierungen werden beim Laden nur auf Bindung geprüft. | `test_pdf_visual_objects`, `test_pdf_import` | Kein PDF im Injection-Lauf | Sicherheit §3.1, PI-03/08 |
| Text → `inspect_document` → Status → GET/POST nach Menschensnapshot → `security_pending` → Start, Freigabe und Abschluss. Nur erfolgreicher Abschluss schreibt `FINAL_HUMAN_APPROVAL`. | `test_pi07_policy`, `test_security_review` | Derselbe Scanner, keine Entscheidung | Sicherheit §3.2, PI-07 |
| S1 → `rest_ranges` außerhalb des eigenen Bereichs → Gateway → 2b-Modellmeldung plus `find_quote` → `UNCLEAR` → gemeinsamer Filter übernimmt → freigegebene `s1-results` → Schicht 1 → menschliche Entscheidung | `test_gate2_transparency`, `test_s1_routes` | Kein Gate 2 | Architektur, PI-01. „Gesamtes Dokument“ in A4-16 ist kein Nachweis vollständiger Suche. |
| S2 → Textblöcke und Abschnittsauswahl → Gateway → Gate 1 → 2a/2b → 3 → Filterpaket und Snapshot → freigegebene `s2-results` → Übersicht → nur zugelassene IDs im Ledger | `test_s2_agents`, `test_p4_gate2`, `test_s2_workflow`, `test_gate_trail_ui` | Kein Maß für unterdrückte Kritik | Architektur, DOC-R16/17 |
| Lokaler HPC-Router → Demo-Principal → `process` → Argumentprüfung → Operator-Unterprozess. Kein Assessment-Gate, kein entsprechendes Lösch-Audit. | `test_prompt_injection_suite`, `test_round3_properties` mit HTTP und abgefangenem Spawn | Kein HPC | Betriebsanleitung und SEC-R7 |

## 2. Bestätigte Befunde

Bestätigt sind die Abschlusssperre auch im rein menschlichen Modus einschließlich Sperrvermerk (HIGH 1, PI-07), die im Ausgangsstand unsichtbaren gestoppten S2-Befunde (HIGH 2, PI-10) und die Herabstufung durch inhaltlich ungeprüfte Gegenstellen (HIGH 3, PI-01). Die S1-UI zeigte am geprüften HEAD bereits Erstantwort und Gegenstelle. Selbstsignale, Literatur-Fehlzuordnung, abweichender Benchmark und fehlende HPC-Rollentrennung sind bestätigt. Die pauschale Bildaussage hatte eine Ausnahme.

## 3. Neue Befunde

Inline-Bilder erreichten die Übernahme, weil der Visitor `INLINE IMAGE` meldete. S1 verlor die ursprüngliche Abwesenheitsbegründung und zeigte teils einen späteren Ereigniszeitpunkt. Die Gegenprüfung fand außerdem eine missverständliche Zustimmung bei erfolgloser Gegenstellensuche und fehlende Scandetails bei gestoppten Befunden.

| Schwere | Befund | Stand |
|---|---|---|
| HIGH | Eine Modellbegründung über 400 Zeichen, mehr als 9 Fundstellen, eine ganzseitige Messspanne oder eine lange Regelbegründung verwarf die gesamte Schicht 1 (`DOC-R20`). Nur bei `ENABLE_S1_EXECUTOR`, Standard ist aus. | Behoben |
| HIGH | Die menschliche Erstbewertung wurde wirksam, auch wenn ihr Ledger-Eintrag scheiterte. Eine Freigabe ohne Beleg war möglich. Gleiche Reihenfolge bei Entscheidung, Abschluss, Feedback, Notiz, Diskussion und Fachentscheidung. | Behoben |
| MEDIUM | Ein verifizierter S2-Befund verliert durch Zusammenführung mit einem unsicheren Kriterienbefund seine Übernehmbarkeit (`DOC-R21`). | Offen, fachlich |
| MEDIUM | Gestoppte Kriterienbefunde, in Gate 1 abgelehnte S2-Befunde und vom gemeinsamen Filter nicht bestandene S1-Antworten waren in der UI nicht als solche erkennbar. | Behoben |
| MEDIUM | Vektorgrafiken, Kachel- und Shading-Muster, Type3-Glyphen und Annotationen passieren den PDF-Import ohne Warnung. | Offen, PI-08 |
| MEDIUM | HPC-Abbruch beendet nur den lokalen Prozess. Der Clusterjob läuft weiter. | Dokumentiert, offen |
| LOW | „Angriffsbeispiel“ an beliebiger Stelle hebt die Planner-Sperre auf. Die Dokumentquarantäne sperrt den Start weiterhin. | Dokumentiert, offen |
| LOW | „Material speichern“ sendet `PUT`, der API-Client lässt nur GET, POST und DELETE zu. Die Funktion kann nicht arbeiten. | Offen, kein Sicherheitsbefund |
| LOW | `POST /cancel` nach Freigabe wirkt, meldet aber 409. | Offen |

## 4. Umgesetzt

S1 sichert ursprüngliche Begründungen und Zeitpunkt. S2 zeigt Original, Nachprüfung, Grundcodes, Modellstand und Fundstellen einschließlich gestoppter Fälle. Der Filterverlauf erteilt keine Übernahmerechte. Der menschliche Export bleibt frei von nicht übernommenen Prüfhinweisen. Nach Freigabe erscheint zuerst der Arbeitsstand, dann die aufklappbare Spur mit Textstellen vor Modellurteilen. Die S1-Spur ist unabhängig vom Kartenlimit abrufbar. Die Wirkung auf Anchoring ist ungemessen. Schicht 1 entfällt bei langen Texten oder vielen Fundstellen nicht mehr. Menschliche Eingaben werden erst nach erfolgreichem Ledger-Eintrag wirksam.

Weitere Änderungen betreffen Literatur-Spannen, neutralere Ortsangaben in den geänderten Ansichten (ältere Texte verwenden weiter „Gegenbeleg“), Scanherkunft, Klassifikator-Embargo für beide Security-Antworten, Inline-Bilder bei neuem Preflight und den gemeinsamen Scanner.

## 5. Bewusst unverändert

Keine neue Bewertungsregel, Wiederaufnahme, Dokumentauswahl, KI-Berechtigung, PDF-Rasterung, Signatur oder HPC-Aktivierung. Keine Neuregistrierung bestehender Dokumente. Legacy-Demo unverändert.

## 6. Tests

Siehe [Messlauf §2.0j](../status_und_validierung.md). Volllauf auf dem Endstand: 2.303 bestanden, 0 fehlgeschlagen, 11 übersprungen (7 Linux-only, 4 deaktivierte PI-07-Sollfälle), Coverage 87,66 %. Ruff, Dokumentationsprüfung und DLP ohne Befund. Fünf gezielte Mutationen wurden auf einem Zwischenstand erkannt. Nicht ausgeführt: Linux-Prozesstests, reale Modelle, Browserprüfung, Docker, Nutzerstudie.

## 7. Verbleibende HIGH-Risiken

Fehlalarme können den menschlichen Abschluss verhindern. Modellurteile und semantisch ungeprüfte Gegenstellen können Kernkritik weiter abschwächen oder aus der aktiven Menge nehmen. Sichtbarkeit entschärft den Informationsverlust. Sie verhindert keine Fehlentscheidung.

## 8. Offene Entscheidungen

Alle Vorschläge benötigen Freigabe. Aufwand ist relativ geschätzt, keine Terminbindung.

| PI | Ist | Empfehlung | Sicherheitswirkung | Verhaltensänderung | Aufwand | Freigabe |
|---|---|---|---|---|---|---|
| 01 | Ort oder Signal kann abschwächen | Signalwirkung trennen, Zweifel einzeln entscheiden | Weniger stille Abschwächung | Andere Zählung und Prüfschritte | Mittel | Ja |
| 02 | Verdeckter Text bleibt nutzbar | Layoutindikatoren symmetrisch markieren, erst nach Messung Statuswirkung | Belegunsicherheit erkennbar | Hinweise, später ggf. nicht prüfbar | Mittel | Ja |
| 03 | Vorschau bei Indikatoren gesperrt | Isoliertes PDFium-Raster nach Lizenzprüfung | Kein PDF-Parser im Browser für Raster, neue native Angriffsfläche | Seitenbilder auf Abruf | Groß | Ja |
| 04 | Notenwörter können Agenten stoppen | Satzweise Redaktion mit Korpus prüfen | Weniger Abdeckungsverlust, Notenverbot erhalten | Teilresultate statt Agentenausfall | Mittel | Ja |
| 05 | „Intern“ verdrängt DOI-Prüfung | Öffentliche IDs lokal prüfen und Konflikt markieren | Weniger übersehene Retraktionshinweise | Zusätzliche Quellenstatus | Klein | Ja |
| 06 | Lokale Selbstprüfwerte | Manifest, Freigabeereignis, separater Anker | Manipulation besser erkennbar | Rollen und Integritätsprüfung ändern sich | Groß | Ja |
| 07 | Auch manuell 423 | Nur manuellen Abschluss entkoppeln, READY FOR APPROVAL | Verfügbarkeit bei unveränderter KI-Sperre | Abschluss trotz Warnung nach Pflichtentscheidungen | Klein | Ja |
| 08 | Bild, Form-XObject und Shading sperren den Import, Vektorgrafik und Annotation nicht | Erst nach PI-03 gekennzeichnet zulassen | Sichtbare Extraktionslücken | Mehr übernehmbare PDFs | Mittel | Ja |
| 09 | Präfix kann Kontext verdrängen | Versioniertes Retrieval-Paket messen | Weniger blinde Bereiche | Andere Modellkontexte | Mittel | Ja |
| 10 | Stopp sichtbar, nicht übernehmbar. Zusammenführung kann verifizierte S2-Befunde verdrängen | Wiederaufnahme, symmetrische Skepsis und Zusammenführungsregel getrennt prüfen | Weniger übersehene Kritik | Befundmenge und Budget ändern sich | Mittel | Ja |

## 9. Betreiberentscheidung HPC

Heute ist die API lokal aktiv. A schaltet sie standardmäßig ab und verlangt Opt-in, geringer Aufwand mit verbleibender Demo-Identität. B erfordert echte Identität und Rechte je Job, hoher Aufwand mit persönlicher Zuordnung. Empfehlung A kurzfristig und B vor Mehrbenutzerbetrieb. Beide erfordern Betreiberfreigabe.

## 10. Invarianten

[Alle 20 mit Testbezug](../status_und_validierung.md). I1, I4, I6 und I15–19 bleiben offen. I5, I10 und I20 sind nur im geprüften Umfang gestützt. I11 ist keine allgemeine Laufzeitpflicht.

## 11. Produktion und Benchmark

Gemeinsam sind Zeilenschnitt, Normalisierung, Matcher, Kontextausnahmen, Limits und Statusbildung. Der [Fensterbenchmark](../evaluation_und_forschung.md) bleibt separat. Keine Aussage über reale Modelle oder End-to-End-Angriffserfolg.

## 12. Audit und Integrität

Die Prüfspur ist eine hashgebundene Kopie im flüchtigen Fall. Der Ledger prüft Reihenfolge und Verkettung. Die KI-Freigabe bleibt ein RAM-Ereignis. Geschützter Endstand, authentifizierte Rollen und Vollständigkeitsnachweis fehlen. [Bindungsumfang](../architektur_und_vertraege.md).

## 13. Reihenfolge

Zuerst PI-07 entscheiden. Danach PI-01/10 und HPC klären. Vor einer Lockerung der PDF-Regeln PI-03 abnehmen und den Altbestand gesondert bewerten. Vor Produktivbetrieb PI-06 mit echter Identität und getrenntem Vertrauensanker schließen.
