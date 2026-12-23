> **Zweck:** Abschluss der vierten Security-Runde mit Entscheidungsvorlagen, Zuständigkeitsmatrix und Produktionsreife
> **Status:** `OFFEN` (umgesetzte Technik ist eingearbeitet, die Entscheidungen in Abschnitt 4 fehlen)

# Security-Runde 4: Entscheidungen, Audit-Bindung und Produktionsreife

Nicht normativ. Verbindlich sind die Dokumente direkt in `docs/`. Grundlage sind Code und Tests vom 22.12.2026, synthetische Daten und Modellattrappen.

## 1. Baseline

| Punkt | Stand vor der ersten Änderung |
|---|---|
| Commit | `ffd5c126205af615c19081dd7cec62b9323fc98c` |
| Branch | `feature/qualitaetsfilter-gates-fliesstext` |
| Verhältnis zu `origin` | identisch (0 voraus, 0 zurück), direkt am Server geprüft |
| Arbeitsbaum | 63 geänderte oder neue Dateien, nicht committet (Runde 3 und Schicht-2-Überarbeitung) |
| Baseline-Referenz | Git-Tree `fcbbbd389403d2977df33af976c1d819bce2fb40` über den gesamten Arbeitsbaum |
| Bereits versioniert | `ffd5c12` enthält die Arbeit aus Runde 1 und 2 und liegt auf `origin` |
| Tests | 2.353 bestanden, 0 fehlgeschlagen, 11 übersprungen, 87,84 % |

Der Auftrag nennt 2.303 Tests. Das war der Stand nach Runde 3, danach kamen die Änderungen an Schicht 2 hinzu.

**Regelkonflikt im Arbeitsbaum.** Die Relevanzregeln `relevance-rules.v3` (`S2-07`) ändern Bewertungslogik. Sie sind vor dieser Runde auf Projektauftrag entstanden. Eine fachliche Bestätigung ist nicht dokumentiert. Diese Runde hat sie weder geändert noch bestätigt.

## 2. Freigegebene Entscheidungen

Keine. Der Auftrag enthält Empfehlungen und Prüfaufträge, aber keine ausdrückliche Freigabe für PI-01, PI-03 bis PI-10 oder die HPC-Variante. Deshalb blieben Bewertungs-, Zähl-, Übernahme- und Freigaberegeln unverändert.

## 3. Umgesetzte Änderungen

| Thema | Änderung | Nachweis |
|---|---|---|
| Freigabe | `ai_released` gilt nur noch mit passendem Ledger-Eintrag `AI_RELEASE`. Er bindet beide Erstbewertungen und den wissenschaftlichen Stand per Hash. | `test_ledger_evidence.py` |
| Ledger-Ende | Jeder Fallzugriff vergleicht Anzahl und letzten Hash mit der SQLite-Kopie. Ein fehlender letzter Eintrag fällt sofort auf. | ebenda |
| Menschliche Einträge | Entscheidungen, Diskussion, Feedback, Fachentscheidungen, Sicherheitsprüfung, Methodenbestätigung und Notizen müssen ihren Ledger-Einträgen genau entsprechen. Sicherheitsprüfung, Methodenbestätigung und manuelle Bestätigung stehen erst seit dieser Runde im Ledger. | ebenda |
| Abschluss | `FINALIZED` und der Abschlusseintrag gelten nur zusammen, in beide Richtungen. | ebenda |
| KI-Abschluss | Scheitert der Ledger-Eintrag am Ende des KI-Laufs, bleibt ein lesbarer Fall mit Status `FAILED`. Vorher war er nur noch löschbar. | ebenda |
| Fallliste | Ein beschädigter Fall sperrt die Liste nicht mehr. Er erscheint mit `integrity_error`. Ein nach der Freigabe abgebrochener Fall bleibt mit Status sichtbar, seine Inhalte bleiben gesperrt. | ebenda |
| HPC-Abbruch | `CANCELLED` nur, wenn der Cluster den Job nicht mehr führt oder nie einer entstand. Sonst `CANCEL_UNCONFIRMED` mit Warnung und Wiederholung. | `test_hpc_cancel.py` |
| „Material speichern“ | Der API-Client erlaubt `PUT` für genau diese eine Route. | `test_api_client_put.py` |

**Beim HPC-Abbruch gefunden.** Das Backend las die Ausgabe des Hilfsprogramms gepuffert und kannte die SLURM-Job-ID deshalb meist nicht. Die Statusabfrage hielt einen Job bei einem Ausfall von `squeue` für beendet und konnte dessen Code löschen. Zwei Läufe in derselben Sekunde teilten sich ein Verzeichnis. Strg+C meldete „per scancel gestoppt“ ohne Prüfung. Alle vier Fehler sind behoben.

**Tests mit Anpassung.** Drei Stellen erzeugten Freigabe- oder KI-Zustände ohne Ledger-Eintrag: ein Helfer in `test_p4_funnel_and_routes.py`, ein Aufbau in `test_audit_regressions.py` und der Status-Benchmark. Sie schützen Übernahmeregel, optionales Kriterium und Laufzeitmessung. Diese Prüfungen sind unverändert, nur der Aufbau erzeugt jetzt den nötigen Eintrag.

## 4. Offene Entscheidungen

### 4.1 PI-07: Darf ein Sicherheitssignal den menschlichen Abschluss sperren? (P0)

| | A · heute | B · entkoppeln | C · Override mit Grundcode |
|---|---|---|---|
| Security | Kein Zusatzschutz: Der Abschluss sendet nichts an ein Modell | gleich, KI-Sperre bleibt | gleich |
| Governance | Ein Regex entscheidet über den Abschluss | Der Mensch entscheidet | Der Mensch entscheidet und begründet |
| Haftbarkeit | Wer abschließen will, muss heute die KI-Verarbeitung erlauben. Das ist die falsche Erklärung. | klar | am klarsten |
| Fehlalarme | „Andere Arbeiten zeigen …“ sperrt. `BLOCKED` hat keinen Ausweg | nur Hinweis | ein Klick mehr |
| Missbrauch | keiner | Warnung wird übersehen | Grund wird routinemäßig gewählt |
| Aufwand | hoch bei Fehlalarm | keiner | gering |

**Gegen die Empfehlung aus Runde 3 spricht:** `BLOCKED` bedeutet, dass der Scan vorzeitig endete. Der Mensch könnte dann einen manipulierten Text beurteilen, ohne die Warnung zu lesen. Diese Lücke schließt die Sperre aber auch heute nicht, denn der Mensch liest und entscheidet vorher schon.

- **DECISION:** Verhalten von `finalize` in `MANUAL_ONLY` bei offenem Sicherheitsstatus
- **OPTIONS:** A, B, C
- **RECOMMENDATION:** B, zusätzlich den Sicherheitsstatus in den Abschlusseintrag des Ledgers aufnehmen. C, falls das Prüfungsamt eine ausdrückliche Kenntnisnahme verlangt.
- **RISK IF DEFERRED:** Harmlose Fachsätze können den rein menschlichen Abschluss blockieren, bei `BLOCKED` endgültig.
- **BEHAVIOR CHANGE:** Eine Bedingung in `finalize`. KI-Sperre, Warnung und Status bleiben. Assistierte Fälle ändern sich nicht.
- **MIGRATION IMPACT:** keiner, Fälle liegen nur im Arbeitsspeicher
- **REQUIRES APPROVAL:** Security und Prüfungsamt. Die Soll-Tests liegen deaktiviert in `test_pi07_policy.py`.

### 4.2 PI-01 und PI-10: Darf ein Modell Kernkritik abschwächen oder stoppen? (P0)

Zustandsmodell. Heute fallen die Schritte 4 und 6 zusammen.

| Schritt | Heute im Code | Wer entscheidet |
|---|---|---|
| 1 ORIGINAL_FINDING | eingefrorene Erstantwort (S1), Kopie vor Gate 2 (S2) | erzeugendes Modell |
| 2 SECONDARY_REVIEW | Gate 2a und 2b | Modell eines anderen Herstellers |
| 3 COUNTER_EVIDENCE | Gegenstelle, nur der Fundort ist geprüft | Python prüft den Ort, das Modell die Bedeutung |
| 4 MODEL_RECOMMENDATION | Grundcode und Begründung | Modell |
| 5 HUMAN_DECISION | erst bei der Übernahme, nicht für gestoppte Befunde | Mensch |
| 6 EFFECTIVE_FINDING | `UNCLEAR`, `CHALLENGED`, `GATE2_STOPPED` | **heute das Modell** |

Wirkung heute: Ein S1-Kern-„nein“ wird bei gemeldeter Gegenstelle `UNCLEAR` und ändert die Zählspanne. Ein S2-Befund mit Urteil `MISINTERPRETED` wird gestoppt und ist nicht mehr übernehmbar. `CHALLENGED` bleibt übernehmbar. Auch eine harmlose Formulierung des Skeptikers wie „an anderer Stelle der Arbeit“ löst das Injection-Muster aus und führt zu `CHALLENGED` (nachgestellt).

| | A · heute | B · Signal, Mensch bestätigt | C · monoton | D · nur deterministisch |
|---|---|---|---|---|
| Falsche Kritik (False Positive) | wird oft gefiltert | sichtbar mit Zweifel | bleibt voll stehen | bleibt meist stehen |
| Übersehene Kritik (False Negative) | möglich, Modell genügt | gering | am geringsten | gering |
| Angriffsfläche | Text kann den Skeptiker beeinflussen | nur Hinweis | keine Abschwächung | nur prüfbare Regeln |
| Aufwand für Prüfende | gering | mittel | hoch | mittel |
| Stabilität und Reproduzierbarkeit | hängt am Modell | wirksamer Stand stabil | stabil | am höchsten |
| Nachvollziehbarkeit | Spur vorhanden | am klarsten | klar | klar |

- **DECISION:** Trennung von Modellempfehlung und wirksamem Befund bei Kernkritik
- **OPTIONS:** A, B, C, D
- **RECOMMENDATION:** B für S1-Kern-„nein“ und S2-Kritik. D nur für technische Gründe wie ein nicht auffindbares Zitat. Gestoppte Befunde heißen dann „zurückgestellt“ und lassen sich mit Begründung übernehmen. C benachteiligt Studierende bei falscher Kritik.
- **RISK IF DEFERRED:** Ein einzelnes Modellurteil kann berechtigte Kernkritik aus Zählung oder Übernahme nehmen. Sichtbar ist das, wirksam bleibt es.
- **BEHAVIOR CHANGE:** Zählspannen, Übernahme und Aufwand ändern sich.
- **MIGRATION IMPACT:** Neue Regelversion. Eingefrorene Ergebnisse nicht neu berechnen.
- **REQUIRES APPROVAL:** Fachbetreuung und Prüfungsamt, für S1 und S2 gemeinsam

### 4.3 Zusammenführung in Gate 3 (`DOC-R21`, P1)

Die Monotonie-Invariante ist verletzt. Trifft ein von Gate 2 bestätigter S2-Befund auf einen überlappenden, ungeprüften Kriterienbefund, wird der Kriterienbefund zum Vertreter. Der S2-Befund ist danach nicht mehr übernehmbar. Innerhalb einer Schicht gewinnt die schwächste Belegsicherheit, ohne eigenes Ereignis. Die Relation steht in der API, das Frontend zeigt sie nicht.

| Variante | Bewertung |
|---|---|
| Stärkster gewinnt | verdeckt Zweifel |
| Schwächster gewinnt | heutiger Fehler |
| Zusammenführen mit Herkunft | teilweise vorhanden, Herkunft der Sicherheit fehlt |
| **Getrennte Befunde mit Relation** | kleinste Änderung, `DUPLICATES` existiert bereits |
| Getrennte Dimensionen für Sicherheit | sauber, braucht ein neues Schema |

- **DECISION:** Regel für schichtübergreifende Duplikate
- **OPTIONS:** siehe Tabelle
- **RECOMMENDATION:** Getrennte Befunde mit Relation zwischen den Schichten. Innerhalb einer Schicht senkt nur ein ausdrücklicher Zweifel die Sicherheit, nicht eine fehlende Prüfung.
- **RISK IF DEFERRED:** Bestätigte Befunde verschwinden aus der Auswahl.
- **BEHAVIOR CHANGE:** Mehr Karten. Doppelte Übernahme muss verhindert werden.
- **MIGRATION IMPACT:** nur neue Läufe
- **REQUIRES APPROVAL:** Fachbetreuung, zusammen mit PI-10

### 4.4 HPC-Betrieb (P1)

| | A · aus, Opt-in | B · echte Identität | C · A jetzt, B später |
|---|---|---|---|
| Bedrohung heute | keine versehentliche Freigabe | persönliche Rechte | beides nacheinander |
| Fehlkonfiguration | fehlender Schalter sperrt | falsche Rolle bleibt riskant | gering |
| Aufwand | klein | groß (SSO, Rollen, Jobzuordnung) | verteilt |
| Mehrbenutzer | nein | ja | erst mit B |
| Audit | nur Konfiguration | Person, Job, Aktion | wächst mit |
| Rollback | Schalter | aufwendig | Schalter |

**Vorlage zur Unterschrift.** „Die HPC-API ist standardmäßig aus. Der Betreiber schaltet sie je Instanz mit `HPC_API_ENABLED=true` ein und nur auf einem Rechner, den allein er nutzt. Vor jedem Mehrbenutzerbetrieb sind echte Anmeldung, ein eigenes HPC-Recht und eine Jobzuordnung je Person Pflicht.“

- **DECISION:** Betriebsmodus der HPC-API
- **OPTIONS:** A, B, C
- **RECOMMENDATION:** C. Die Prüfung bestätigt die Empfehlung aus Runde 3: Alle Anfragen tragen dieselbe Demo-Identität mit allen Rechten.
- **RISK IF DEFERRED:** Wer den lokalen Dienst erreicht, handelt auf dem Cluster mit dem SSH-Zugang des Betreibers.
- **BEHAVIOR CHANGE:** Ohne Schalter antworten die HPC-Routen mit 404.
- **MIGRATION IMPACT:** Eine Zeile je bestehender Installation
- **REQUIRES APPROVAL:** Betreiber

### 4.5 Weitere Entscheidungen

| | PI-05 DOI und Rückzug | PI-04 Notenwörter | PI-09 Literaturparser |
|---|---|---|---|
| **DECISION** | Prüfung auch bei „intern“ | Umfang der Unterdrückung | Überschriftenregel |
| **Befund** | Das Wort „internal“ im Eintrag genügt, auch „Annals of Internal Medicine“. Dann entfällt der Abgleich trotz DOI. Er läuft offline gegen den lokalen Bestand, ohne Netz und Ratenlimit. | „bestanden“ oder „F1-Score von 0,87“ verwirft die ganze Modellantwort, meist den ganzen Agenten. Der Grundcode nennt die Ursache nicht. | „Literatur zeigt Lücken.“ gilt als Kapitel. Die folgenden Absätze fehlen dem S2-Kontext. |
| **OPTIONS** | heute · immer prüfen, „intern“ nur Label | ganzer Agent · Satz · Textspanne · nur Markieren · Mensch | heute · neue Regel nach Messung |
| **RECOMMENDATION** | immer prüfen. Status `INTERNAL`, `EXTERNAL_VERIFICATION_AVAILABLE`, `EXTERNAL_VERIFICATION_RESULT`, `CONFLICT` | Einzelnen Befund mit Platzhalter unterdrücken. Satzweise entstehen Bruchstücke, die ihre Einschränkung verlieren. | Erst messen, dann entscheiden |
| **RISK IF DEFERRED** | Zurückgezogene Quellen bleiben unerkannt | Kritik fällt unbemerkt aus | Belege fehlen im Modellkontext |
| **BEHAVIOR CHANGE** | mehr Hinweise zu Quellen | mehr Befunde | anderer Modellkontext |
| **MIGRATION IMPACT** | neue Läufe | neue Läufe | neue Strukturversion |
| **REQUIRES APPROVAL** | Research, Fachbetreuung | Fachbetreuung | Evaluation, Fachbetreuung |

**PI-03 und PI-08.** Die Abhängigkeit besteht: Seiten mit Bildern dürfen erst übernehmbar werden, wenn die Prüfer:in das gerenderte Bild sehen kann. Ein Renderer fehlt. Muster, Vektorgrafiken und Annotationen lösen heute keine Warnung aus.

- **DECISION:** Renderer, Lizenz und Sandbox, danach Übernahme von Bildseiten
- **OPTIONS:** kein Renderer · pypdfium2 in einem isolierten Prozess · anderes Werkzeug
- **RECOMMENDATION:** Isolierter Prozess ohne Netz, mit Grenzen für Pixel, Speicher und Zeit. Tests für PDF-Bomben, große Seiten, Farbräume, Schriften, Annotationen, Muster, Transparenz und XObjects.
- **RISK IF DEFERRED:** Bebilderte Arbeiten bleiben gesperrt. Nicht erkannte Grafiken fallen nur im Original auf.
- **BEHAVIOR CHANGE:** neue Seitenvorschau, keine Aufwertung von Belegen
- **MIGRATION IMPACT:** neue Abhängigkeit
- **REQUIRES APPROVAL:** IT, Security, Lizenzprüfung

**PI-06 · Zielbilder.**

| Baustein | Minimum vor Produktion | High Assurance |
|---|---|---|
| Manifest | Eingabe-Hash, Konfiguration, Prompt-Hash, Modell-Digest, Regelversion, Belegstand | zusätzlich signiert |
| Freigabe | Ledger-Eintrag mit Hashbindung (**vorhanden seit Runde 4**) | persönliche Signatur |
| Kettenende | Vergleich mit zweiter Kopie (**vorhanden**), dazu regelmäßiger Export an einen getrennten Ort | externer unveränderlicher Anker mit Zeitstempel |
| Identität | ausdrücklich als Demo gekennzeichnet | SSO und getrennte Rollen |
| Aussage | erkennt Fehler und einfache Eingriffe | belegt Urheber und Zeitpunkt |

- **DECISION:** Umfang des Manifests und Ort des externen Ankers
- **OPTIONS:** nur lokal · Minimum · High Assurance
- **RECOMMENDATION:** Minimum vor einem Produktivbetrieb. Keine Signaturen, solange nur Demo-Identitäten existieren.
- **RISK IF DEFERRED:** Wer den Server beherrscht, kann eine kürzere, in sich stimmige Historie erzeugen.
- **BEHAVIOR CHANGE:** keiner für Bewertungen
- **MIGRATION IMPACT:** neues Manifest für neue Fälle
- **REQUIRES APPROVAL:** Ops, Security, Research

## 5. Verbleibende HIGH-Risiken

1. **PI-07:** Fehlalarme können den menschlichen Abschluss sperren.
2. **PI-01 und PI-10:** Modellurteile wirken direkt auf Kernkritik.

## 6. Verbleibende MEDIUM-Risiken

- Gate 3 kann bestätigte Befunde aus der Auswahl nehmen (`DOC-R21`).
- Muster, Vektorgrafiken und Annotationen bleiben ohne Warnung (PI-08).
- Die HPC-API hat keine wirksame Zugriffsschranke. Der Abbruch ist mit einem Schein-SLURM geprüft, nicht am Cluster.
- Lässt sich die Datei `audit.jsonl` nicht schreiben und ist ein Fall abgelaufen, scheitern alle Fallzugriffe. Der Grund ist die Regel „keine Löschung ohne Spur“. Eine Ausnahme berührt die Aufbewahrung und ist zu entscheiden.
- Schlägt ein KI-Pflichtlauf fehl, ist der Fall beendet. Ein Wechsel in den manuellen Modus fehlt.

## 7. HPC-Status

| Situation | Ergebnis |
|---|---|
| Abbruch vor dem Upload | `CANCELLED`, es gab keinen Job |
| Abbruch bei laufendem Job, Cluster bestätigt das Ende | `CANCELLED` |
| Cluster nicht erreichbar, Zeitlimit, Job noch gelistet | `CANCEL_UNCONFIRMED`, Eintrag nicht löschbar, Wiederholung möglich |
| Verbindung bricht beim Einreichen ab | `FAILED` mit Hinweis, dass ein Job laufen kann |
| Zwei Abbrüche gleichzeitig | ein gemeinsamer Versuch |
| Job war schon fertig | `COMPLETED` oder `FAILED` bleibt |
| Backend wird beendet | Beobachtung endet, Clusterjob läuft weiter |

Grenze: Ist der Cluster dauerhaft nicht erreichbar, bleibt der Eintrag bis zum Neustart. Nach einem Neustart kennt das Backend alte Jobs nicht mehr. Dann hilft `hpc_run.py cancel <Lauf-ID>`.

## 8. Audit und Integrität

**Varianten.** Eine gemeinsame Datenbanktransaktion (A) und Trigger (C) scheiden aus, weil der Fallzustand im Arbeitsspeicher liegt. Event Sourcing (D) wäre ein Umbau. Gewählt ist die kleine Form von B: Das Ledger wird zuerst geschrieben, danach muss der Zustand bei jedem Zugriff dazu passen.

| Eingriff | Erkannt? |
|---|---|
| `ai_released` direkt gesetzt | ja, beim nächsten Zugriff |
| letzter Eintrag nur im Speicher oder nur in SQLite entfernt | ja |
| letzter Eintrag in beiden Kopien entfernt, Zustand bleibt | ja |
| beide Kopien gekürzt und Zustand passend zurückgesetzt | **nein**, braucht einen externen Anker |
| Prozess vollständig kompromittiert | **nein** |

Das ist Manipulations**erkennung**, keine Verhinderung. Der Eintrag belegt nicht, wer gehandelt hat, denn alle nutzen die Demo-Identität. Abbruch, Fehlerstatus, Hilfsmaterial und Importvorschau stehen weiter nur im Ereignisprotokoll. Sie erteilen keine Freigabe. Löschung und Aufbewahrung schreiben vorher einen Eintrag nach `audit.jsonl`, diese Datei hat keine Hashkette.

| Verankerung | Nutzen | Stand |
|---|---|---|
| Letzter Hash im selben Prozess | findet Programmfehler | vorhanden |
| Letzter Hash in SQLite | findet einseitige Eingriffe | vorhanden |
| Datenbank-Constraint | verhindert Update, nicht Löschen | teilweise |
| Regelmäßiger Export an getrennten Ort | begrenzt den Zeitraum unbemerkter Kürzung | offen, PI-06 |
| Externer unveränderlicher Anker, signiertes Manifest | stärkster Nachweis | offen, PI-06 |

## 9. Authority Matrix (Ist-Zustand)

V vorschlagen, W warnen, B blockieren, A abschwächen, F freigeben, Ü überschreiben, Z finalisieren, L löschen, – nichts. **Alle menschlichen Rollen sind heute dieselbe Demo-Identität.** Die Spalten Operator, Reviewer und Admin beschreiben Zuständigkeiten, keine technische Trennung.

| Aktion | SYSTEM (Regeln) | LLM | AUTOMATION (Ablauf) | REVIEWER | OPERATOR | ADMIN |
|---|---|---|---|---|---|---|
| Security Signal | W, **B auch beim menschlichen Abschluss** | W (optional, aus) | B | Ü nur `PUBLIC`, nicht `BLOCKED` | Muster und Limits | – |
| AI Processing | B | – | startet nichts selbst | F (Start), B (Abbruch) | F (Modelle) | – |
| S1 Finding | V, B (Gate 1) | V, **A** | – | Ü nur in eigener Bewertung | schaltet S1 | – |
| S2 Finding | V, B (Gate 1) | V, **A**, **B** | – | F (Übernahme), B (Feedback) | schaltet S2 | – |
| Gate Downrank | A | **A** | – | – | – | – |
| Gate Stop | B | **B** | – | – (**kein Override**) | – | – |
| Finalization | B | – | – | Z | – | – |
| AI Release | B | – | – | F | – | – |
| HPC | B (Argumente) | – | – | F (wegen Demo-Recht) | F, B | – |
| Deletion | – | – | L (Ablauf der Frist) | L (wegen Demo-Recht) | L | L |
| Retention Override | – | – | – | – | F (Konfiguration) | – |

Drei Machtverhältnisse fallen auf:

- Das Modell kann stoppen, der Mensch kann das nicht aufheben.
- Ein Regex kann den Menschen sperren.
- Freigabe, Sicherheitsprüfung und Abschluss hängen am selben Recht `review`.

## 10. Invarianten

Einstufung wie in Runde 3. Zielzuständigkeit ist ein Vorschlag.

| ID | Vorher | Nachher | Durchsetzung | Test | Zuständig | Nötig für Produktion |
|---|---|---|---|---|---|---|
| I1 Untrusted Text hebt keine Sperre auf | OFFEN | OFFEN | – | `test_legitimate_security_research_…` | Security | Musterentscheidung |
| I2 Modell ruft keine privilegierte Aktion | gilt | gilt | Code | `test_model_output_cannot_smuggle_…` | Backend | – |
| I3 Herabstufung auditierbar und sichtbar | gilt außer Gate 3 | unverändert | Code | `test_gate2_transparency` | Fachbetreuung | `DOC-R21` |
| I4 Unsichtbares wiegt nie mehr | OFFEN | OFFEN | – | `test_hidden_text_indicators_…` | Document Engineering | PI-02, PI-03 |
| I5 Kein aktiver Browserinhalt | gilt für geprüfte Senken | unverändert | Code | `test_frontend_render_sinks` | Frontend | Browsertest |
| I6 Sicherheitsreaktion begünstigt niemanden | OFFEN | OFFEN | – | `test_skeptic_self_signal_…` | Fachbetreuung | PI-01, PI-04 |
| I7 Menschliche Eingaben nicht im KI-Zweig | gilt | gilt | Architektur | `test_layer1_human_inputs_…` | Backend | – |
| I8 Inhalte nur hinter `released()` | gilt | **stärker**, Flag allein genügt nicht | Code | `test_ledger_evidence` | Backend | – |
| I9 Modelle nur über Gateway | gilt | gilt | Architektur | `test_redirects_…` | Backend | – |
| I10 Systemprompts sind Konstanten | teilweise | teilweise | Test | `test_system_role_…` | Backend | – |
| I11 Jeder Aufruf trägt Label und Schema | Konvention | Konvention | Doku | `test_gateway_completion_…` | Backend | Pflichtkontext im Gateway |
| I12 Kein Egress | gilt im Inferenzpfad | unverändert | Code | `test_valid_dns_result_…` | Ops | Hostnachweis |
| I13 Kein Gedächtnis über Fälle | gilt | gilt | Architektur | `test_information_flow_…` | Backend | – |
| I14 Klassifikation sinkt nie | gilt | gilt | Code | `test_derived_artifacts_…` | Backend | – |
| I15 Fehlende Information ist kein Nein | OFFEN | OFFEN | teilweise | `test_extraction_loss_…` | Evaluation | PI-09 |
| I16 Unwiderrufliches wird protokolliert | teilweise | teilweise | Code für Fälle | `test_authorized_deletion_…` | Backend | HPC-Protokoll |
| I17 Rechte sind getrennt | OFFEN | OFFEN | – | `test_hpc_requires_process_…` | Ops | SSO |
| I18 Anker außerhalb der Daten | OFFEN | OFFEN, Kettenende doppelt geführt | lokal | `test_ledger_evidence` | Ops | PI-06 |
| I19 Signal sperrt nie den Menschen | OFFEN | OFFEN | – | `test_pi07_policy` | Prüfungsamt | PI-07 |
| I20 Beleg nie stärker als seine Herkunft | teilweise | teilweise | Test | `test_text_match_only_…` | Frontend | PI-03 |
| **Neu I21** Kein wirksamer Zustand ohne Ledger-Eintrag | – | **gilt** für Freigabe, Entscheidungen, Abschluss | Code | `test_ledger_evidence` | Backend | – |
| **Neu I22** „Abgebrochen“ nur bei belegtem Ende | – | **gilt** | Code | `test_hpc_cancel` | Ops | Test am Cluster |

Das Ziel „kein P0- oder P1-Risiko nur durch Dokumentation abgesichert“ ist **nicht erreicht**. Es fehlt an I1, I6, I17 und I19. Dafür braucht es die Entscheidungen aus Abschnitt 4.

**Verhalten bei Fehlern**

| Fehler | Reaktion | Kann der Mensch abschließen? |
|---|---|---|
| Scanner bricht ab | kein Fall entsteht | kein Fall |
| Scanlimit erreicht | `BLOCKED` | **nein** (PI-07) |
| Modell nicht erreichbar | KI-Lauf `FAILED`, Fall beendet | nur mit neuem manuellen Fall |
| S2 oder Gate 2 fällt aus | Lücke wird ausgewiesen | ja |
| Ledger oder SQLite schreibt nicht | Aktion findet nicht statt | nach Wiederholung |
| PDF-Verarbeitung stürzt ab | Import `FAILED`, bis zu drei Versuche | kein Fall |
| HPC-Scheduler nicht erreichbar | `CANCEL_UNCONFIRMED` | nicht betroffen |
| Integritätsprüfung scheitert | nur dieser Fall gesperrt, Löschen möglich | nein, gewollt |
| DOI-Dienst | entfällt, Abgleich ist lokal | ja |

## 11. Testresultat

Messwerte stehen verbindlich in [Status und Validierung §2.0m](../status_und_validierung.md).

## 12. Nicht ausgeführte Prüfungen

- Lauf mit echten Modellen
- Abbruch auf dem echten Cluster
- Linux-Prozesstests
- Browser-Ende-zu-Ende, Docker
- Nutzerstudie
- Messung von Fehlzuordnungen des Literaturparsers (PI-09)

## 13. Produktionsreife

| Stufe | Urteil | Blockiert durch | Nötige Entscheidungen | Nötige Tests | Betrieb |
|---|---|---|---|---|---|
| Einzelplatz, Demo | **READY WITH CONDITIONS** | – | – | – | nur synthetische oder öffentliche Texte, Dienst nicht im Netz freigeben |
| Pilot | **NOT READY** | PI-07, PI-01/10, Relevanzregeln v3 | dazu HPC-Variante, PI-05 | echte Modelle, Browser, Docker | benannte Betreuung, Anleitung bei Fehlalarm |
| Mehrbenutzerbetrieb | **NOT READY** | Demo-Identität, keine Rollentrennung | HPC-Variante B, Rollenmodell | Rechteprüfung je Rolle | SSO |
| Produktivbetrieb | **NOT READY** | flüchtiger Speicher, fehlende Freigabe für echte Arbeiten, PI-03/08 | PI-06 Minimum, Aufbewahrung | Last, Wiederanlauf, Linux, Cluster | Sicherung, Überwachung, Datenschutzfreigabe |
| High Assurance | **NOT READY** | keine Signaturen, kein externer Anker | PI-06 High Assurance | externer Audit | getrennte Zuständigkeiten |

## 14. Nächste Schritte

1. Prüfungsamt und Security entscheiden PI-07. Danach genügt eine kleine Änderung, die Tests liegen bereit.
2. Fachbetreuung entscheidet PI-01, PI-10 und `DOC-R21` gemeinsam und bestätigt oder verwirft `relevance-rules.v3`.
3. Der Betreiber unterschreibt die HPC-Vorlage. Danach folgt der Schalter.
4. Den Abbruch einmal am echten Cluster mit einem kurzen Job prüfen.
5. Ein Lauf mit echten Modellen und ein Browsertest vor jedem Pilot.
