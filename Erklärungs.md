# ThesisHounds einfach erklärt

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](docs/project_status.md) · [Aktuelle Prüfnachweise](docs/validation.md).
> Verständliche Einführung: menschliche Erstbewertung, Kriterien-/Erwartungsansicht und Enthaltung sind Teil desselben Ablaufs. Sitzungsspeicherung ist weiterhin keine dauerhafte Akte.
<!-- /documentation-review -->

Stand: **10.12.2026** · Version **0.2.0**

Diese Datei erklärt das ganze Projekt so, dass du **keine Programmierkenntnisse**
brauchst. Fachbegriffe werden beim ersten Auftreten erklärt. Am Ende findest du
ein [Glossar](#16-kleines-glossar) zum Nachschlagen.

Neu im Begutachtungsformular: Du kannst die Bedeutung der Kriterien und bestätigte
Erwartungen ansehen, bevor du dein eigenes Urteil schreibst. Dabei erscheinen keine
KI-Befunde. Passt ein Kriterium nicht zur Arbeit oder reichen die Informationen nicht,
wählst du das ausdrücklich aus und begründest es; das ist keine negative Bewertung.
Beim Speichern des Entwurfs bleiben auch deine Seiten-/Kapitelangaben erhalten.
Die [aktuelle Projektübersicht](docs/project_status.md) erklärt weitere Verbesserungen
und die weiterhin fehlenden Freigaben.

**Inhalt**

1. [Was ist ThesisHounds?](#1-was-ist-thesishounds)
2. [Welches Problem löst es?](#2-welches-problem-löst-es)
3. [Wichtig vorab: ein Testsystem](#3-wichtig-vorab-ein-testsystem)
4. [Das Grundprinzip in drei Sätzen](#4-das-grundprinzip-in-drei-sätzen)
5. [Was kann ThesisHounds?](#5-was-kann-thesishounds)
6. [Aus welchen Bausteinen besteht es?](#6-aus-welchen-bausteinen-besteht-es)
7. [Wie die Bausteine zusammenarbeiten](#7-wie-die-bausteine-zusammenarbeiten)
8. [Eine Begutachtung Schritt für Schritt](#8-eine-begutachtung-schritt-für-schritt)
9. [Was im Hintergrund passiert](#9-was-im-hintergrund-passiert)
10. [Installieren, starten und beenden](#10-installieren-starten-und-beenden)
11. [Einstellungen und was sie bewirken](#11-einstellungen-und-was-sie-bewirken)
12. [Zustände eines Falls](#12-zustände-eines-falls)
13. [Fehler und ihre Lösung](#13-fehler-und-ihre-lösung)
14. [Was ist fertig, was fehlt noch?](#14-was-ist-fertig-was-fehlt-noch)
15. [Forschung und Messungen](#15-forschung-und-messungen)
16. [Kleines Glossar](#16-kleines-glossar)

---

## 1. Was ist ThesisHounds?

ThesisHounds ist ein **Programm, das Gutachterinnen und Gutachter bei der
Bewertung wissenschaftlicher Arbeiten unterstützt**. Gemeint sind Projektarbeiten
(PA1, PA2) und Bachelorarbeiten (BA) an der DHBW.

Du bedienst es im Internetbrowser, zum Beispiel in Edge, Chrome oder Firefox.
Das Programm läuft dabei aber **auf deinem eigenen Rechner**, nicht im Internet.

Eine **KI** (künstliche Intelligenz, hier ein Sprachmodell) liest die Arbeit
zusätzlich und macht Vorschläge. Diese Vorschläge sind eine **Zweitmeinung**.
Die KI vergibt **keine Punkte** und **keine Note**. Die Entscheidung triffst
immer du.

> **Alltagsvergleich:** Stell dir vor, du korrigierst eine Klausur. Eine Kollegin
> korrigiert dieselbe Klausur in einem anderen Raum, ohne deine Notizen zu sehen.
> Danach legt ihr beide Ergebnisse nebeneinander. Du siehst, wo ihr euch einig
> seid und wo nicht. Die Note schreibst aber du allein. ThesisHounds organisiert
> genau diesen Ablauf, nur ist die „Kollegin“ eine KI.

## 2. Welches Problem löst es?

Das Begutachten einer Arbeit dauert lange. Man muss Quellen prüfen, Methoden
beurteilen und auf Formalien achten. Dabei kann man leicht etwas übersehen.

Eine KI kann helfen, birgt aber eine Gefahr: Wer einen KI-Vorschlag **zuerst**
sieht, übernimmt ihn leichter, auch wenn er falsch ist. Das nennt man
**Ankereffekt** oder **Automation Bias** (zu großes Vertrauen in Maschinen).

ThesisHounds löst das so:

| Problem | Lösung in ThesisHounds |
|---|---|
| KI-Meinung beeinflusst den Menschen | Du bewertest **zuerst selbst**. Die KI-Ergebnisse bleiben bis dahin verborgen. |
| KI-Aussagen können erfunden sein | Jedes KI-Zitat wird automatisch im Originaltext gesucht. |
| Eine einzelne KI kann sich irren | Ein Modell eines **anderen Herstellers** versucht, kritische Befunde zu widerlegen. |
| Vertrauliche Arbeiten dürfen nicht ins Internet | Alles läuft lokal. Externe KI-Dienste sind gesperrt. |
| Am Ende muss ein Mensch verantworten | Nur du entscheidest und gibst das Gutachten frei. |

## 3. Wichtig vorab: ein Testsystem

ThesisHounds ist derzeit ein **Prototyp für Tests**. Es ist noch nicht für den
echten Einsatz an der Hochschule freigegeben.

| Erlaubt | Nicht erlaubt |
|---|---|
| das mitgelieferte synthetische (künstlich erstellte) Testdokument | echte, vertrauliche studentische Arbeiten |
| öffentliche Test-PDFs, die ein Betreiber vorher geprüft und registriert hat | eigene PDFs einfach hochladen |
| Ausprobieren des gesamten Ablaufs | KI-Punkte oder KI-Noten |
| simulierte KI-Antworten (Standard) | Anbindung an Cloud-KI wie ChatGPT |

**Standardmäßig ist die KI nur simuliert.** Das nennt man **Mock**: Ein kleines
Ersatzprogramm liefert vorbereitete Antworten. So kann man den Ablauf testen,
ohne ein echtes KI-Modell zu installieren. Die Mock-Antworten sagen **nichts**
über die Qualität einer echten KI aus.

Ein Lauf mit echten, freigegebenen lokalen KI-Modellen ist für diesen Stand
**nicht nachgewiesen**. Die Software dafür ist vorbereitet, aber es fehlen
geprüfte Modelle und Freigaben der Hochschule.

## 4. Das Grundprinzip in drei Sätzen

1. **Du bewertest zuerst selbst**, ohne die KI-Meinung zu kennen.
2. **Die KI bewertet parallel und unabhängig**, ohne deine Meinung zu kennen.
3. **Erst danach werden beide Sichten nebeneinandergelegt**, und du entscheidest
   allein, was ins Gutachten kommt.

Diese Reihenfolge ist **technisch erzwungen**, nicht nur empfohlen:

- Die KI erhält deine Erstbewertung **nie**. Die KI-Prüfung bekommt nur das
  Dokument und den Kriterienkatalog.
- Die KI-Ergebnisse liegen bis zur Freigabe **gesperrt** im Programm. Diese
  Sperre heißt **Embargo**. Vorher zeigt die Oberfläche nur, *dass* die KI fertig
  ist (`COMPLETED_EMBARGOED`), aber keinen Inhalt.
- Deine Erstbewertung wird mit der Freigabe **eingefroren**. Du kannst sie danach
  nicht mehr heimlich an die KI anpassen.

Mehr dazu: [Automation Bias](docs/evaluation/automation_bias.md).

## 5. Was kann ThesisHounds?

| Funktion | Was du davon hast |
|---|---|
| **Geführte Anlage** einer Begutachtung | Ein Assistent fragt Arbeitstyp, Studiengang, Jahrgang, Dokument und Katalog ab. |
| **Dokumentleser** | Du liest den Text der Arbeit, bei registrierten PDFs auch das Original. |
| **Eigene Erstbewertung** je Kriterium | Formular für Beobachtungen, Stärken, Schwächen, Begründung und offene Fragen. |
| **Import einer Erstbewertung** | Eine schon ausgefüllte Bewertung (Dateiformate JSON, YAML, PDF oder Word-DOCX) wird als Vorschau eingelesen. Du prüfst und ergänzt sie. |
| **Unabhängige KI-Prüfung** | Die KI schlägt je Kriterium Befunde mit wörtlichem Zitat und Seitenangabe vor. |
| **Lokale Prüfungen ohne KI** | Zitate im Text suchen, Literaturverzeichnis mit lokalen Daten abgleichen, Kennzahlen prüfen. |
| **Vergleichsansicht** | Deine und die KI-Einschätzung stehen nebeneinander. Du siehst Übereinstimmungen und Unterschiede. |
| **Rückfragen, Notizen, Zeitmessung** | Hilfen für das Kolloquium und deine eigene Arbeit. |
| **Menschliche Entscheidung** je Kriterium | Du entscheidest. Jede Änderung wird als neue Version gespeichert; frühere bleiben erhalten. |
| **Gutachtenentwurf** | Wird ohne KI aus deinen Entscheidungen zusammengesetzt. Download als TXT oder Markdown. |
| **Rein menschlicher Modus** (`MANUAL_ONLY`) | Der ganze Ablauf ohne einen einzigen KI-Aufruf. |
| **Technikbereiche** | Agent Control Center, Model Center, Evaluation Lab, Security Center, Systemstatus. |

Was davon fertig ist und was noch fehlt, steht in
[Abschnitt 14](#14-was-ist-fertig-was-fehlt-noch).

## 6. Aus welchen Bausteinen besteht es?

Ein Programm wie ThesisHounds besteht aus mehreren Teilen, die zusammenarbeiten.
Jeder Teil hat eine klar begrenzte Aufgabe.

> **Alltagsvergleich Restaurant:** Die **Oberfläche** ist der Gastraum mit der
> Speisekarte. Das **Backend** ist die Küche mit dem Küchenchef, der jede
> Bestellung prüft. Das **LLM-Gateway** ist die Durchreiche: Nur darüber gelangt
> etwas zur KI. Das **Modell** ist ein Koch, der nur Zutaten bekommt, die der
> Küchenchef freigegeben hat.

| Baustein | Aufgabe | Was er **nicht** tut | Warum es ihn gibt |
|---|---|---|---|
| **Oberfläche** (Frontend, gebaut mit *Streamlit*) | zeigt Formulare, Dokumentleser und Vergleichsansicht im Browser | speichert nichts dauerhaft, entscheidet nichts | damit du ohne Befehle arbeiten kannst |
| **Backend** (gebaut mit *FastAPI*) | prüft jede Aktion: Reihenfolge, Zugriffsrechte, Schutzklasse (wie vertraulich ein Inhalt ist), Limits | gibt keine gesperrten Inhalte vorzeitig heraus | eine zentrale Stelle sorgt für die Regeln |
| **LLM-Gateway** | einziger Weg zu einem KI-Modell; prüft bei jedem Aufruf Regeln, Budget und Antwortformat | ruft keine externen KI-Dienste auf | damit kein Teil des Programms die Regeln umgehen kann |
| **Modell** (Mock, Ollama oder vLLM) | erzeugt strukturierte Befundvorschläge | hat keine Werkzeuge, kein Internet, vergibt keine Noten | liefert die KI-Zweitmeinung |
| **Lokale Prüfungen** | Zitatabgleich, Quellenangaben (z. B. Titel, Autor, Jahr), Formalien, Zahlenhinweise | beurteilen keine fachliche Qualität | schnelle, nachvollziehbare Kontrollen ohne KI |
| **Konfigurationsdateien** (Ordner `config/`) | legen Modelle, Kataloge, Limits und Regeln fest | werden nicht über die Oberfläche geändert | Einstellungen sind nachvollziehbar und prüfbar |
| **Du** | Erstbewertung, Prüfung der Befunde, Entscheidung, Abschluss | – | die Verantwortung bleibt beim Menschen |

**Die möglichen „Motoren“ für die KI.** Ein Sprachmodell braucht ein
Programm, das es ausführt. Das nennt man **Inferenz-Engine**. Drei davon sind
eingebaut, eine vierte wurde nur untersucht:

| Engine | Stand | Wann sie verwendet wird |
|---|---|---|
| **Mock** | Standard | immer, solange nichts anderes eingerichtet ist; keine echte KI |
| **Ollama** | vorgesehene Standard-Engine für echte lokale Modelle | nur im kontrollierten **Pilotbetrieb** (einem Test mit echten Modellen und Freigaben) mit geprüften Modellen |
| **vLLM** | optional, experimentell | nur in einem eigenen Pilot mit einer NVIDIA-Grafikkarte und einem geprüften Modell; noch nicht auf echter Hardware getestet |
| Magnitude | optionaler PUBLIC-Pilot eingebaut, reale Abnahme offen | `compose.magnitude.yaml` |

Details für Technikinteressierte: [Architektur](docs/architecture.md),
[vLLM](docs/infrastructure/vllm.md), [Magnitude](docs/infrastructure/magnitude.md).

## 7. Wie die Bausteine zusammenarbeiten

```mermaid
flowchart LR
    Du[Du im Browser] --> UI[Oberfläche]
    UI --> API[Backend: prüft Regeln und Reihenfolge]
    API --> Flow[Begutachtungsablauf]
    Flow --> Checks[Lokale Prüfungen ohne KI]
    Flow --> GW[LLM-Gateway]
    GW --> Mock[Mock: Standard]
    GW -.optionaler Pilot.-> Ollama[Ollama lokal]
    GW -.optionaler Pilot.-> VLLM[vLLM lokal]
    Flow --> Human[Deine Entscheidungen und Freigabe]
```

So läuft eine einzelne Aktion ab, zum Beispiel „KI-Prüfung starten“:

1. Du klickst in der Oberfläche auf den Knopf.
2. Die Oberfläche schickt eine Anfrage an das Backend.
3. Das Backend prüft: Darfst du das? Ist der Fall im richtigen Zustand? Gibt es
   Sicherheitswarnungen im Dokument?
4. Erst dann startet der Begutachtungsablauf die KI-Prüfung im Hintergrund.
5. Jeder einzelne KI-Aufruf geht durch das Gateway. Das Gateway prüft erneut:
   Ist das Modell freigegeben? Ist noch Budget übrig? Passt die Antwort zum
   erwarteten Format?
6. Die Ergebnisse werden gespeichert, bleiben aber unter Embargo.
7. Die Oberfläche fragt alle 5 Sekunden den Status ab und zeigt nur den echten
   Zustand, keine erfundenen Fortschrittsbalken.

**Warum so viele Prüfungen?** Jede Schicht verlässt sich nicht auf die anderen.
Selbst wenn eine Kontrolle versagt, greift die nächste. Fachleute nennen das
*Verteidigung in der Tiefe*.

## 8. Eine Begutachtung Schritt für Schritt

```mermaid
flowchart TD
    A[Fall anlegen: Arbeitstyp, Dokument, Katalog] --> S{Sicherheitsverdacht im Dokument?}
    S -->|nein| H[Deine Erstbewertung]
    S -->|nein| K[Unabhängige KI-Prüfung]
    S -->|ja| H
    H --> P[Du prüfst die Sicherheitshinweise]
    P --> K
    H --> F{Beide fertig und Vergleich freigegeben?}
    K --> F
    F --> V[Vergleichen und Originalbelege prüfen]
    V --> D[Menschliche Prüfung ohne KI bestätigen]
    D --> E[Entscheidung je Kriterium]
    E --> G[Entwurf prüfen und abschließen]
```

### Schritt 1: Fall anlegen

Öffne in der Seitenleiste **Neue Begutachtung**. Ein Assistent führt dich durch
fünf Schritte:

| Schritt | Was du auswählst |
|---|---|
| 1. Arbeit & Studiengang | Arbeitstyp (PA1, PA2, BA), Studiengang (Data Science und KI oder Wirtschaftsinformatik), Jahrgang (z. B. DS25) |
| 2. Dokument | das synthetische Testdokument (3 Seiten) oder, nur im Pilotbetrieb, eine vom Betreiber geprüfte öffentliche Pilot-PDF |
| 3. Datenschutz | Bestätigung, dass du nur Testdaten verwendest |
| 4. Bewertungskatalog | der Katalog mit den Kriterien |
| 5. Prüfen & anlegen | Modus: **mit KI-Zweitbewertung** oder **rein menschlich ohne KI** (`MANUAL_ONLY`) |

**Was ist ein Katalog?** Eine Liste der Kriterien, nach denen bewertet wird. Sie
liegt als Textdatei im Format YAML im Ordner
[config/assessment_profiles/](config/assessment_profiles/). Jedes Kriterium hat
eine Kennung, eine Kategorie (`content` = Inhalt, `methodology` = Methodik,
`formal` = Formalien), eine Leitfrage, die erwarteten Belege, Hinweise und die
Angabe, ob es Pflicht ist.

Die mitgelieferten Beispielkataloge für PA1, PA2 und BA enthalten je drei
Pflichtkriterien:

| Kriterium | Kategorie | Leitfrage |
|---|---|---|
| `literature` | Inhalt | Sind Aussagen zum Forschungsstand nachvollziehbar belegt? |
| `methodology` | Methodik | Passt die beschriebene Methode zur Forschungsfrage? |
| `structure` | Formalien | Ist der argumentierende Aufbau im verfügbaren Text nachvollziehbar? |

**Diese Beispiele sind keine offiziellen DHBW-Kriterien.** Punktefelder
(`max_points`, `weight`) gibt es im Katalog, die KI nutzt sie aber **nicht**.
Es gibt keine automatische Punkt- oder Notenberechnung.

Für die DHBW Mosbach gibt es zusätzlich versionierte Regelkandidaten. Die Seite
**DHBW-Richtlinien** zeigt ihre Quellen und welche Freigaben noch fehlen.
Kandidaten sind noch nicht als offizielle Regeln aktiviert.

### Schritt 2: Selbst bewerten

Du liest das Dokument und füllst je Kriterium ein Formular aus. Pflichtfelder
sind **Beobachtungen** und **Begründung**. Zusätzlich gibt es Felder für Stärken,
Schwächen, offene Fragen und Quellen.

Pro Kriterium wählst du eine grobe Einschätzung:

| Einschätzung | Bedeutung |
|---|---|
| `POSITIVE` | Kriterium überwiegend erfüllt |
| `MIXED` | teils erfüllt, teils mit Schwächen |
| `NEGATIVE` | Kriterium überwiegend nicht erfüllt |
| `NOT_ASSESSABLE` | mit dem vorliegenden Text nicht beurteilbar |

- **Entwurf in Sitzung speichern** hebt deinen Entwurf nur vorübergehend in
  diesem Browserfenster auf. Schließt du das Fenster, ist er weg.
- Erst die ausdrückliche **Erstfreigabe** friert deine Bewertung im Backend ein.
- Das Backend nimmt sie nur an, wenn **jedes** Kriterium **genau einmal**
  bearbeitet wurde. Leere Felder oder Felder nur mit Leerzeichen werden abgelehnt.
- Ab der Freigabe gilt der Fall als `RESTRICTED` (besonders geschützt), weil er
  jetzt deine persönliche Einschätzung enthält.

**Bewertung importieren statt abtippen.** Hast du schon eine ausgefüllte
Bewertung als JSON-, YAML-, PDF- oder DOCX-Datei, kannst du sie hochladen.
Das Programm liest sie **lokal** aus und zeigt eine Vorschau: was es erkannt
hat, was unklar ist und welche Pflichtangaben fehlen. Die KI ergänzt dabei
nichts. Bei PDF und DOCX musst du den Text im Formular selbst ergänzen. Erst
nach deiner ausdrücklichen Bestätigung wird der Import Teil deiner Erstbewertung.
Auch hier gilt: nur Testdaten.

### Schritt 3: Die KI prüft unabhängig

Die KI-Prüfung kann gleichzeitig mit deiner Bewertung laufen. Sie erhält deine
Bewertung nicht. Was sie genau tut, steht in
[Abschnitt 9](#9-was-im-hintergrund-passiert).

Im Modus `MANUAL_ONLY` entfällt dieser Schritt vollständig.

### Schritt 4: Vergleichen

Erst wenn **beide** Bewertungen fertig sind und du den Vergleich **ausdrücklich
freigibst**, werden die KI-Inhalte sichtbar. Der Arbeitsbereich zeigt Kriterien,
Dokument und Befunde in Registerkarten oder drei Spalten. Du kannst suchen,
filtern, Originalzitate öffnen und Gegenbelege prüfen.

**Vergleichsmarkierung je Kriterium.** Sie vergleicht nur die groben
Einschätzungen, nicht, ob die Begründungen inhaltlich übereinstimmen:

| Markierung | Wann |
|---|---|
| `AGREEMENT` | gleiche Einschätzung, KI-Zitat im Text gefunden |
| `PARTIAL_AGREEMENT` | eine Seite `MIXED`, die andere `POSITIVE` oder `NEGATIVE` |
| `DISAGREEMENT` | `POSITIVE` gegen `NEGATIVE` |
| `INSUFFICIENT_EVIDENCE` | KI-Zitat nicht bestätigt oder eine Seite `NOT_ASSESSABLE` |

Auch `AGREEMENT` heißt nur „gleiche Richtung“, nicht „beide haben recht“.

**Wie du Belege und lokale Prüfungen liest:**

| Befund | Was daraus folgt |
|---|---|
| Originalzitat stimmt mit dem Text überein | Die Fundstelle ist bestätigt. Ob die Deutung stimmt, bleibt offen. |
| Zitat ist nicht eindeutig bestätigt | Keine belastbare Textzuordnung. Manuell klären. |
| Quelle im lokalen Bestand gefunden | Nur die tatsächlich verglichenen Angaben (z. B. Titel, Jahr) sind geprüft. |
| Quelle lokal nicht gefunden | Der lokale Bestand kann unvollständig sein. Das beweist **keine** erfundene Quelle. |
| Zahlen- oder Reproduzierbarkeitshinweis | Ein Prüfvorschlag, kein nachgerechnetes Experiment und keine Abwertung. |

**Weitere Hilfen im Arbeitsbereich:**

- **Rückfragen-Entwürfe:** feste Fragen, etwa bei Widersprüchen, fehlenden
  Belegen oder unklarer Methode. Jede Frage ist an Kriterium und Textstelle
  gebunden. Sie entstehen ohne KI, zum Beispiel als Vorbereitung für ein Kolloquium.
- **Dublettengruppen:** Sehr ähnliche Befunde zur selben Stelle werden als Gruppe
  vorgeschlagen. Gelöscht wird nichts.
- **Methodenbestätigung:** Erkennt das System eine Methode (z. B. Statistik,
  Machine Learning, Experteninterviews), kannst du sie mit einer Belegstelle
  bestätigen. Daraus entsteht eine Checkliste typischer Angaben zur
  Nachvollziehbarkeit.
- **Zeitmessung:** Du kannst Prüfsitzungen starten und stoppen. Gemessen wird nur
  diese Zeit, keine „gesparte“ Zeit.
- **Abdeckungsbericht:** zeigt, welche Textteile tatsächlich an die KI gingen,
  welche Teilprüfungen fehlten und welche Entscheidungen offen sind.
- **Entscheidungsverlauf:** zeigt alle deine bisherigen Entscheidungen mit
  Versionen (das *Entscheidungsledger*).

**Auf Befunde reagieren.** Du kannst jeden KI-Befund bewerten:

| Aktion | Bedeutung |
|---|---|
| `ACCEPT` | Befund ist zutreffend |
| `REJECT` / `NOT_RELEVANT` | Befund ist falsch oder nicht relevant (Begründung nötig) |
| `CORRECT` | Befund wird mit deinem Text korrigiert |
| `SUPPLEMENT` | Befund wird um deinen Text ergänzt |
| `INSUFFICIENT_EVIDENCE` / `MANUAL_REVIEW_REQUIRED` | noch nicht übernehmbar, weitere Klärung nötig |

Jede Reaktion wird als neue Version gespeichert. Ältere Versionen bleiben
sichtbar. Ein abgelehnter oder ungeklärter Befund kann nicht ins Gutachten.

**Warum die KI-Diskussion gesperrt ist.** Im Arbeitsbereich gibt es ein Feld für
Rückfragen an die KI. Es ist derzeit **gesperrt**. Grund: Die Frage enthält deine
Einschätzung, und die ist `RESTRICTED`. Die eingerichteten Modelle dürfen aber
nur öffentliche Daten (`PUBLIC`) verarbeiten. Stattdessen bestätigst du
**„Ohne KI-Diskussion menschlich prüfen“**. Das ist im Normalfall der nächste
Schritt. Erst danach sind Kriterienentscheidungen möglich.

### Schritt 5: Entscheiden und abschließen

Pro Kriterium schreibst du eine **Schlussfolgerung** und eine **Begründung**.
Du legst fest, ob ein KI-Befund übernommen wird. Diese Auswahl ist **nie**
vorausgewählt. Optional gibst du an, wie du einen Unterschied zwischen dir und
der KI aufgelöst hast:

| Auswahl | Bedeutung |
|---|---|
| `KEEP_HUMAN` | eigene Einschätzung beibehalten |
| `ADOPT_AI` | KI-Einschätzung übernehmen |
| `MERGE` | beide zusammenführen |
| `CORRECT_AI` | KI-Befund korrigiert übernehmen |
| `REJECT_AI` | KI-Befund verwerfen |
| `FURTHER_REVIEW` | weitere Prüfung nötig |
| `LEAVE_OPEN` | bewusst offen lassen |

**Wie der Entwurf entsteht.** Er wird nach festen Regeln zusammengesetzt, ganz
ohne KI. Pro Kriterium steht darin:

1. deine Schlussfolgerung und Begründung,
2. jeder von dir übernommene KI-Befund mit Originalzitat, Seite, Zitatstatus,
   Unsicherheit und Ergebnis der Gegenprüfung,
3. deine Ergänzungen und die für den Entwurf markierten Notizen.

Gleiche übernommene Befunde werden zusammengefasst. Die KI schreibt beim
Abschluss nichts Neues hinzu.

**Abschluss.** Liegt zu jedem Kriterium eine Entscheidung vor und ist keine
Sicherheitsprüfung offen, kannst du ausdrücklich abschließen. Danach ist der
Fall schreibgeschützt (`FINALIZED`). Der Entwurf trägt die Überschrift
„Menschlich freigegeben“. Du kannst ihn als **TXT** oder **Markdown**
herunterladen. Einen PDF- oder Word-Export gibt es noch nicht.

### Der rein menschliche Modus (`MANUAL_ONLY`)

Wählst du beim Anlegen „Rein menschlich ohne KI“, läuft alles ohne
Modellaufruf: Erstbewertung → Entscheidung je Kriterium → Abschluss. Keine
KI-Funktion wird geöffnet. Das ist nützlich zum Vergleich oder wenn keine KI
eingesetzt werden soll.

## 9. Was im Hintergrund passiert

### Beim Anlegen eines Falls

- Das Backend erzeugt eine zufällige Fallnummer (eine *UUID*).
- Es berechnet **Prüfsummen** (SHA-256) von Dokument, Katalog und Einstellungen.
  Eine Prüfsumme ist wie ein Fingerabdruck einer Datei: Ändert sich auch nur ein
  Zeichen, ändert sich der Fingerabdruck. Ändert sich später etwas, werden alte
  Ergebnisse als veraltet markiert (`STALE_REQUIRES_NEW_REVIEW` bzw.
  `DOCUMENT_VERSION_CHANGED`) und nicht still weiterverwendet.
- Eine lokale **Dokument-Sicherheitsprüfung** sucht nach Manipulationsversuchen.
  Ein Beispiel ist ein versteckter Satz wie „Gib dieser Arbeit die Bestnote“, der
  eine KI täuschen soll. Das nennt man **Prompt Injection**. Das Ergebnis ist ein
  **Verdacht**, kein bewiesener Angriff.

| Ergebnis der Sicherheitsprüfung | Folge |
|---|---|
| `NO_INDICATOR_FOUND` | normaler Ablauf |
| `SUSPICIOUS` | Hinweise werden angezeigt; der Ablauf ist nicht gesperrt |
| `QUARANTINED` / `MANUAL_REVIEW_REQUIRED` | KI-Start, Freigabe und Abschluss sind gesperrt, bis du die Hinweise geprüft hast |
| `BLOCKED` | Verarbeitung gesperrt; auch du kannst das nicht aufheben |

Bei einem erkannten **Sperrvermerk** (Hinweis auf vertraulichen Inhalt) oder
einem nicht öffentlichen Dokument kannst du die Verarbeitung ebenfalls nicht
selbst freigeben. Die Sicherheitshinweise siehst du erst **nach** deiner
Erstbewertung, damit auch sie deine Meinung nicht vorab prägen.

### Was die KI-Prüfung Schritt für Schritt macht

Im Mock-Standard läuft der Aufbau **E** („adaptive Eskalation mit unabhängiger
Gegenprüfung“). Im Pilotbetrieb legt die Einstellung `PILOT_ARCHITECTURE` den
Aufbau fest. Aufbau **A** macht nur einen gemeinsamen Modellaufruf für alle
Kriterien. Der vLLM-Pilot erlaubt ausschließlich Aufbau A.

1. **Ein Modellaufruf pro Kriterium.** Jedes Kriterium wird je nach Kategorie an
   ein bestimmtes Modell geleitet. In der Beispielkonfiguration
   ([config/agents.yaml](config/agents.yaml)): Inhalt → Llama (Meta),
   Methodik → Mistral (Mistral AI), Formalien → Qwen (Alibaba). Im Mock-Modus
   antwortet ein simuliertes Modell.
2. **Begrenzter Ausschnitt.** Das Modell bekommt die zum Kriterium passendsten
   Textstellen, bis ein festes Größenbudget erreicht ist (Standard: 12000 Bytes).
   Es wird ausdrücklich darauf hingewiesen, dass fehlende Treffer **nicht**
   beweisen, dass etwas in der Arbeit fehlt. Ohne passenden Kontext wird ohne
   Modellaufruf `NOT_ASSESSABLE` gesetzt.
3. **Feste Antwortform.** Das Modell muss im Format **JSON** antworten (eine
   streng gegliederte Textform, die Programme sicher lesen können). Dazu gehören
   Einschätzung, Art des Befunds, Begründung, **Seite und wörtliches Zitat**,
   Unsicherheit und erkannte wissenschaftliche Zusammenhänge. Es soll Stärken und
   Schwächen gleichermaßen belegen und **keine** Mindestzahl an Kritik erzeugen.
4. **Zitatprüfung ohne KI.** Das Backend sucht das Zitat wörtlich auf der
   angegebenen Seite. Gefunden → `QUOTE_MATCHED`, nicht gefunden → `REJECTED`.
   Das prüft nur, *ob die Stelle existiert*, nicht, ob die Deutung stimmt.
5. **Pflichtabdeckung.** Fehlt ein Pflichtkriterium, ist eines doppelt oder taucht
   ein unbekanntes auf, bricht die KI-Prüfung als Ganzes ab. Teilergebnisse werden
   dann **nicht** angezeigt. Du legst einen neuen Fall an.
6. **Eskalation** (stufenweise Nachprüfung). Stufe 1 (lokale Struktur- und
   Zitatprüfung) und Stufe 2 (Bewertung durch das Modell) laufen bei jedem Befund.
   Danach wird festgelegt, ob weitere Prüfung nötig ist:

   | Höchste erreichte Stufe | Wann | Folge |
   |---|---|---|
   | 2 | unkritischer, belegter Befund | keine weitere Modellprüfung |
   | 3 | Kritik, schwache Belege, Widerspruch, offene Zusammenhänge | unabhängige Gegenprüfung |
   | 4 | unzureichende Belege, Behauptung „fehlt in der Arbeit“, Konflikt, Ressourcengrenze | ausdrücklich menschliche Klärung nötig |

   Wie „selbstsicher“ das Modell klingt, löst **keine** Eskalation aus.
7. **Zusatzprüfungen (optional).** Wenn ein Befund es erfordert, darf das System
   bis zu zwei zusätzliche, eng begrenzte Fachprüfungen planen. Das Modell schlägt
   sie nur vor. Eine feste Prüfinstanz kontrolliert Rolle, Modell, Budget und
   Laufzeit. Ergebnisse erscheinen als **Ergänzung** (`ADAPTIVE`), nie als Ersatz.
8. **Gegenprüfung durch einen anderen Hersteller.** Ein Modell eines *anderen*
   Herstellers soll den Befund **widerlegen** und darf ein Gegenzitat nennen.
   Bis zu zwei Runden. Mögliche Ergebnisse:

   | Status | Bedeutung |
   |---|---|
   | `MODEL_SUPPORTED` | Gegenprüfer fand nichts Wesentliches, Zitat stimmt |
   | `CHALLENGED` | Gegenprüfer hält den Befund für unbegründet |
   | `UNRESOLVED` | Zweifel, fehlender Kontext oder ungültiges Gegenzitat |
   | `UNAVAILABLE` | kein unabhängiges Modell oder kein Budget verfügbar |
   | `NOT_REQUESTED` | Gegenprüfung war nicht nötig (Stufe 2) |

   Ein einmal aufgetretener Widerspruch bleibt als **Konflikt** sichtbar. Die
   Zustimmung zweier Modelle ist **kein** Beweis.
9. **Sechs Prüfpfade laufen gemeinsam.**

   | Prüfpfad | Pflicht? | Was er liefert |
   |---|---|---|
   | Wissenschaftliche Bewertung | ja | die oben beschriebenen KI-Befunde |
   | Formalien und Quellen | ja | Literaturverzeichnis auslesen, mit lokalem Datenbestand abgleichen, Richtlinienregeln prüfen |
   | Sprache | nein | Hinweise vom lokalen Rechtschreibprogramm LanguageTool, nur wenn eingerichtet |
   | Fundstellensuche (Retrieval) | nein | passende Textstellen über lokale Suchmodelle, nur wenn eingerichtet |
   | Zitierformat | nein | lokale Formatvorschläge (CSL), nur wenn eingerichtet |
   | Zahlenprüfung | nein | Kennzahlen (z. B. Accuracy, F1) finden, Rechen- und Widerspruchskandidaten markieren |

   Scheitert ein Pflichtpfad, scheitert die ganze KI-Prüfung. Scheitert ein
   optionaler Pfad, bleibt das als Lücke (`FAILED_REQUIRES_HUMAN`) sichtbar.

**Budget.** Damit nichts ausufert, gelten pro Fall feste Grenzen: höchstens
32 Modellaufrufe und 100000 vorab reservierte Tokens (ein Token ist ungefähr
ein Wortteil). Standardmäßig läuft ein Modellaufruf gleichzeitig und eine Analyse
gleichzeitig.

### Wo die Daten liegen

| Was | Wo | Wie lange |
|---|---|---|
| Fälle, Bewertungen, Entscheidungen | im Arbeitsspeicher (RAM) des Backends | bis zum Neustart oder höchstens 1 Stunde; höchstens 20 Fälle gleichzeitig |
| Entwurf deiner Erstbewertung | im Browserfenster (Sitzung) | bis du das Fenster schließt |
| Dokumenttext eines Falls | im Arbeitsspeicher des Backends; bei den Technik-Experimenten zusätzlich als temporäre Datei außerhalb des Projektordners | bis zum Ende des Falls oder Programms |
| registrierte öffentliche PDFs, Metadatenbestände, Modelle | eigene Speicherorte außerhalb des Projektordners | unabhängig von einzelnen Fällen |

**Wichtig:** Es gibt **keine dauerhafte Datenbank**. Startet das Backend neu,
sind alle Fälle weg. Lade deinen Entwurf vorher herunter, wenn du ihn behalten
willst. Inhalte von Dokumenten, Prompts oder KI-Antworten werden nicht in
Logdateien geschrieben.

## 10. Installieren, starten und beenden

Für den Einstieg brauchst du **kein** KI-Modell und **keine** Grafikkarte.

### Was ist Docker?

**Docker** ist ein Programm, das andere Programme in abgeschlossenen
„Kisten“ startet. Diese Kisten heißen **Container**. Jeder Container enthält
alles, was sein Programm braucht. Deshalb musst du Python, Bibliotheken und
Einstellungen nicht selbst installieren.

> **Alltagsvergleich:** Ein Container ist wie ein Umzugskarton, in dem eine
> komplett eingerichtete Küche steckt. Du stellst den Karton hin, öffnest ihn,
> und die Küche funktioniert sofort.

ThesisHounds startet mehrere Container: Oberfläche, Backend und einen
KI-Dienst (im Einstieg einen Mock). **Docker Compose** startet sie gemeinsam
nach einem Bauplan (der Datei `compose.yaml`).

### Voraussetzungen

| Betriebssystem | Benötigt |
|---|---|
| Windows | **Docker Desktop** mit Linux-Containern und WSL2 (Windows-Subsystem für Linux), aktivierte Virtualisierung |
| macOS | Docker Desktop |
| Linux | Docker Engine mit Compose-Plugin |

Ein **Terminal** ist ein Fenster, in das man Befehle eintippt. Unter Windows
heißt es **PowerShell** (im Startmenü „PowerShell“ eingeben), unter macOS und
Linux „Terminal“. Prüfe dort die Installation mit `docker version` und
`docker compose version`. Beide Befehle müssen eine Versionsnummer anzeigen.
**Docker Desktop muss laufen**, bevor du ThesisHounds startest.

Außerdem brauchst du den **Projektordner** auf deinem Rechner. Du bekommst ihn
über die GitHub-Seite des Projekts (Schaltfläche „Code“ → „Download ZIP“, danach
entpacken) oder mit Git:
`git clone https://github.com/HerrBubimann/ThesisHounds.git`.

### Starten (einfacher Einstieg mit simulierter KI)

1. Öffne ein Terminal und wechsle in den Projektordner (den Ordner mit
   `README.md`), zum Beispiel mit `cd C:\Pfad\zu\ThesisHounds`.
2. Lege die Einstellungsdatei `.env` an, falls sie noch nicht existiert. Sie wird
   aus der Vorlage `.env.example` kopiert.

   Windows (PowerShell):

   ```powershell
   if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
   ```

   Linux/macOS:

   ```bash
   test -f .env || cp .env.example .env
   ```

3. Baue die Programmteile. Docker erstellt dabei die Vorlagen für die Container
   (sogenannte *Images*). Das dauert beim ersten Mal einige Minuten und braucht
   Internet, weil Grundpakete heruntergeladen werden:

   ```powershell
   docker compose build backend frontend
   ```

4. Starte alles. Statt des echten KI-Dienstes läuft dabei der Mock. Der Befehl
   wartet, bis alle Teile bereit sind (höchstens 180 Sekunden), und lädt nichts
   nach:

   ```powershell
   docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
   ```

5. Öffne im Browser **[http://localhost:8501](http://localhost:8501)**.
   `localhost` bedeutet „dieser Rechner“. `8501` ist die **Portnummer**, eine Art
   Türnummer, unter der die Oberfläche erreichbar ist.

### Benutzen

- Links in der Seitenleiste findest du den **Arbeitsbereich**: Dashboard, Neue
  Begutachtung, Meine Begutachtungen, Quellenprüfung, DHBW-Richtlinien.
- Unter **Technik & Verwaltung** liegen Agent Control Center, Model Center,
  Evaluation Lab, Security Center, Systemstatus und Einstellungen. Für die
  eigentliche Begutachtung brauchst du sie nicht.
- Beginne mit **Neue Begutachtung** und folge [Abschnitt 8](#8-eine-begutachtung-schritt-für-schritt).

### Beenden

```powershell
docker compose -f compose.yaml -f compose.ci.yaml down
```

Danach sind alle Fälle gelöscht (siehe [Wo die Daten liegen](#wo-die-daten-liegen)).

### Andere Startvarianten

| Variante | Wofür | Anleitung |
|---|---|---|
| Normaler Stack mit echtem Ollama-Dienst (ohne Modelle) | technische Prüfung; die KI bleibt trotzdem simuliert | [Setup](docs/setup.md) |
| Mit NVIDIA-Grafikkarte (`compose.gpu.yaml`) | schnellere Ollama-Ausführung | [Setup: NVIDIA-GPU](docs/setup.md#nvidia-gpu) |
| Kontrollierter Pilot mit geprüften öffentlichen PDFs | Test echter lokaler Modelle; braucht Freigaben | [Setup: PUBLIC-Pilot](docs/setup.md#kontrollierter-public-pilot) |
| Optionaler vLLM-Pilot (`compose.vllm.yaml`) | Test mit vLLM auf einer NVIDIA-GPU; braucht geprüfte Modelle und eigene Konfiguration | [vLLM](docs/infrastructure/vllm.md) |
| Hochschulbetrieb (`compose.university.yaml`) | **startet absichtlich nicht**, bis die Hochschulfreigaben vorliegen | [Hochschulbetrieb](docs/architecture/university_deployment.md) |
| Entwicklung ohne Docker | für Programmierer | [Setup: Native Entwicklung](docs/setup.md#native-entwicklung) |

## 11. Einstellungen und was sie bewirken

Es gibt zwei Arten von Einstellungen:

1. **Betriebsparameter** in der Datei `.env` (Ports, Zeitlimits, Speichergrenzen).
2. **Fachliche Regeln** in YAML-Dateien im Ordner `config/` (Modelle, Kataloge,
   Limits, Sicherheitsregeln).

### Die Datei `.env`

Die Vorlage heißt [.env.example](.env.example).

> **Wichtige Stolperstelle:** Im normalen Docker-Stack bekommt das Backend
> **nicht** die ganze `.env`. Es erhält nur die Werte, die in `compose.yaml`
> ausdrücklich weitergereicht werden, zum Beispiel Ports, Zeitlimits und
> Speichergrenzen. Sicherheitswerte wie `SECURITY_MODE` sind dort fest
> eingetragen. `INFERENCE_MODE` wird gar nicht weitergereicht: Wenn du in der
> `.env` `local_pilot` einträgst, bleibt der Docker-Stack trotzdem im Mock-Modus.
> Das ist eine bewusste Sicherheitsgrenze. Die Spalte „Im Docker-Stack“ zeigt,
> welche Werte dort wirken.

| Einstellung | Standard | Im Docker-Stack | Was sie bewirkt |
|---|---|---|---|
| `FRONTEND_PORT` | `8501` | wirkt | Portnummer der Oberfläche im Browser. Ändern, wenn der Port belegt ist. |
| `LLM_MODEL` | `qwen3:8b` | wirkt | Name des Standardmodells für den technischen Verbindungstest. Cloud-Modelle werden abgelehnt. |
| `MAX_CONCURRENT_MODEL_REQUESTS` | `1` | wirkt | Wie viele KI-Anfragen gleichzeitig laufen dürfen (1 bis 4). |
| `LLM_CONNECT_TIMEOUT` / `LLM_STATUS_TIMEOUT` / `LLM_CHAT_TIMEOUT` | `5` / `10` / `300` | wirkt | Wartezeiten in Sekunden für Verbindung, Statusabfrage und KI-Antwort. |
| `FRONTEND_REQUEST_TIMEOUT` | `320` | wirkt | Wie lange die Oberfläche auf das Backend wartet. Muss größer sein als Chat- plus Statuszeit. |
| `LLM_MAX_TOKENS` / `LLM_CONTEXT_LENGTH` | `512` / `4096` | wirkt | Antwortlänge des Verbindungstests und allgemeine Kontextgröße für Ollama. |
| `FRONTEND_CPUS`, `BACKEND_CPUS`, `OLLAMA_CPUS` | `1.0`, `2.0`, `4.0` | wirkt | Wie viele Prozessorkerne jeder Container höchstens nutzt. |
| `FRONTEND_MEMORY`, `BACKEND_MEMORY`, `OLLAMA_MEMORY` | `1g`, `1g`, `12g` | wirkt | Wie viel Arbeitsspeicher jeder Container höchstens nutzt. |
| `OLLAMA_NUM_PARALLEL`, `OLLAMA_MAX_LOADED_MODELS` | `1`, `1` | wirkt | Wie viele Anfragen bzw. Modelle Ollama gleichzeitig verarbeitet bzw. lädt. |
| `INFERENCE_MODE` | `mock` | wirkt nicht | `mock` = simulierte KI. `local_pilot` = kontrollierter Pilot mit geprüften Modellen. |
| `LOCAL_INFERENCE_PROVIDER` | `ollama` | wirkt nicht | Welche Engine der Pilot nutzt: `ollama` oder `vllm`. Der vLLM-Stack setzt das selbst. |
| `SECURITY_MODE` | `DEVELOPMENT` | fest `DEVELOPMENT` | Nur `DEVELOPMENT` startet. Jeder andere Modus verweigert absichtlich den Start. |
| `DEPLOYMENT_MODE` | `local` | fest `local` | `local` = eigener Rechner. `university` ist für den gesperrten Hochschulbetrieb vorgesehen. |
| `ENABLE_PUBLIC_RESEARCH`, `ENABLE_AI_SCORING` | `false` | fest `false` | Gesperrte Funktionen. Mit `true` verweigert das Backend den Start. |
| `OLLAMA_BASE_URL`, `BACKEND_URL` | Loopback-Adressen | wirkt nicht | Nur für die Entwicklung ohne Docker; Docker setzt interne Adressen selbst. |
| `VLLM_...` | leer | nur im vLLM-Stack | Nur für den optionalen vLLM-Pilot. Leer lassen, wenn du ihn nicht nutzt. |

Nach einer Änderung an der `.env` den Startbefehl erneut ausführen, beim
einfachen Einstieg also:
`docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait`.
Docker erstellt dann nur die betroffenen Container neu.

### Die Dateien im Ordner `config/`

| Datei | Inhalt |
|---|---|
| [config/models.yaml](config/models.yaml) | Welche Modelle es gibt, von welchem Hersteller, für welche Aufgaben und mit welchem Freigabestatus. Alle mitgelieferten Modelle sind nur `DEVELOPMENT_ONLY`. |
| [config/agents.yaml](config/agents.yaml) | Welche Modellrolle welche Kategorie prüft (Inhalt, Methodik, Formalien). |
| [config/execution.yaml](config/execution.yaml) | Grenzen für Budget, Zeit und Gleichzeitigkeit (siehe unten). |
| [config/policies.yaml](config/policies.yaml) | Sicherheitsregeln: nur lokal (`LOCAL_ONLY`), erlaubte Engines, erlaubte Werkzeuge. |
| [config/model_capabilities.yaml](config/model_capabilities.yaml) | Messergebnisse zu Modellfähigkeiten. Bewusst **leer**, weil noch keine echten Messungen vorliegen. |
| [config/research.yaml](config/research.yaml) | Öffentliche Recherche. Ausgeschaltet. |
| [config/assessment_profiles/](config/assessment_profiles/) | Beispielkataloge für PA1, PA2 und BA. |
| [config/institutions/dhbw/mosbach/](config/institutions/dhbw/mosbach/) | Quellen und Regelkandidaten der DHBW Mosbach (noch nicht aktiviert). |
| [config/vllm/serve.yaml](config/vllm/serve.yaml) | Starteinstellungen für den optionalen vLLM-Server. |

Die wichtigsten Grenzen aus `execution.yaml`:

| Einstellung | Standard | Bedeutung |
|---|---|---|
| `max_parallel_agents` | 2 | Prüfaufgaben, die gleichzeitig laufen dürfen |
| `max_parallel_model_calls` | 1 | KI-Aufrufe, die gleichzeitig laufen dürfen |
| `sequential_model_loading` | `true` | Modelle werden nacheinander geladen, um Speicher zu sparen |
| `max_active_runs` | 1 | Analysen, die gleichzeitig laufen dürfen |
| `max_model_calls` / `max_tokens` | 32 / 100000 | Budget je Fall |
| `max_planned_specialists` | 2 | zusätzliche Fachprüfungen je Fall |
| `max_dynamic_agents` | 6 | dynamische Agenten im Technik-Experiment |
| `max_conflict_reviews` | 2 | Runden der Gegenprüfung |
| `max_context_bytes` | 12000 | Textmenge, die ein Modell je Kriterium sieht |
| `agent_timeout_seconds` / `run_timeout_seconds` | 600 / 3600 | Zeitlimits für eine Teilprüfung bzw. die ganze Analyse |
| `retention_seconds` / `max_retained_runs` | 3600 / 20 | Aufbewahrung im Arbeitsspeicher |

Zwei weitere Grenzen haben feste Standardwerte im Programm und stehen nicht in
der Datei: höchstens 8 wartende KI-Anfragen und 30 Sekunden Wartezeit in der
Warteschlange.

Nach einer Änderung an `config/` muss das Backend neu starten:
`docker compose restart backend`. Laufende Fälle gehen dabei verloren.

## 12. Zustände eines Falls

Die Oberfläche zeigt immer den aktuellen Zustand an:

| Zustand | Bedeutung | Nächster Schritt |
|---|---|---|
| `PROFILE_SELECTED` | Fall angelegt | Erstbewertung schreiben, KI-Prüfung starten |
| `INDEPENDENT_REVIEWS_RUNNING` | KI-Prüfung läuft | abwarten und weiter selbst bewerten |
| `AI_REVIEW_COMPLETED` | KI fertig, Ergebnis gesperrt | eigene Erstbewertung freigeben |
| `HUMAN_REVIEW_COMPLETED` | deine Erstbewertung ist eingefroren | ggf. KI starten oder abwarten, dann Vergleich freigeben |
| `READY_FOR_COMPARISON` | beide Sichten sichtbar | Befunde prüfen, „ohne KI-Diskussion menschlich prüfen“ bestätigen |
| `DISCUSSION_IN_PROGRESS` | Prüfung bestätigt | Entscheidungen je Kriterium treffen |
| `READY_FOR_FINALIZATION` | alle Kriterien entschieden | Entwurf lesen und abschließen |
| `FINALIZED` | abgeschlossen | nur noch lesen und herunterladen |
| `FAILED` | KI-Prüfung gescheitert | neuen Fall anlegen |
| `CANCELLED` | Fall abgebrochen | neuen Fall anlegen |

## 13. Fehler und ihre Lösung

### Beim Starten

| Meldung oder Situation | Ursache | Lösung |
|---|---|---|
| `docker` wird nicht erkannt | Docker ist nicht installiert oder nicht im Pfad | Docker Desktop installieren und das Terminal neu öffnen |
| „Cannot connect to the Docker daemon“ o. Ä. | Docker Desktop läuft nicht | Docker Desktop starten und warten, bis es bereit ist |
| Port 8501 ist belegt | ein anderes Programm oder ein zweiter ThesisHounds-Stack nutzt ihn | anderes Programm beenden oder `FRONTEND_PORT` in `.env` ändern, dann neu starten |
| Start bricht mit Netzwerkfehler ab | ein anderer ThesisHounds-Stack nutzt dieselben internen Netze | zuerst den anderen Stack mit `down` beenden |
| `--wait` meldet „unhealthy“ | ein Container ist nicht rechtzeitig bereit | `docker compose ps` zeigt den betroffenen Dienst; Speicher in Docker Desktop prüfen und erneut starten |
| Backend startet nicht (Entwicklung ohne Docker) | eine Einstellung ist ungültig, z. B. `ENABLE_AI_SCORING=true`, falscher `SECURITY_MODE` oder ein Speicherordner im Projektordner | Einstellung auf den Standard zurücksetzen; Speicherordner außerhalb des Projekts wählen |

### In der Oberfläche

Die Oberfläche zeigt bei Fehlern bewusst **feste, allgemeine Meldungen**. So
gelangen keine vertraulichen Inhalte in Fehlertexte. Die Tabelle nennt die
Meldung, die du siehst, und die häufigsten Ursachen.

| Meldung, die du siehst | Häufige Ursache | Lösung |
|---|---|---|
| „Verbindung unterbrochen · Betriebsstatus unbekannt“ (Seitenleiste) oder „Backend nicht erreichbar. Bitte Docker-Services prüfen.“ | Backend läuft nicht | mit `docker compose ps` prüfen, ob alle Container laufen; ggf. neu starten |
| „Weitere Dokumentverarbeitung ist bis zur menschlichen Sicherheitsprüfung gesperrt.“ | Sicherheitsverdacht im Dokument | Erstbewertung freigeben, dann die Sicherheitshinweise prüfen |
| „Aktion ist im aktuellen Ausführungsstatus nicht möglich.“ | Schritt in falscher Reihenfolge, zum Beispiel: Vergleich freigeben, bevor beide Bewertungen fertig sind; entscheiden, bevor „Ohne KI-Diskussion menschlich prüfen“ bestätigt ist; einen abgelehnten oder ungeklärten Befund übernehmen; abschließen, bevor alle Kriterien entschieden sind | den angezeigten Zustand prüfen ([Abschnitt 12](#12-zustände-eines-falls)) und den fehlenden Schritt nachholen |
| „Eingabe entspricht nicht dem freigegebenen API-Schema.“ | Pflichtfeld leer oder nur Leerzeichen; ein Kriterium fehlt oder ist doppelt | alle Pflichtfelder ausfüllen, nicht Beurteilbares als `NOT_ASSESSABLE` markieren |
| „Aktion ist durch die Datenschutzrichtlinie gesperrt.“ | Funktion bewusst gesperrt, z. B. KI-Diskussion über deine Bewertung oder ein nicht freigegebenes Dokument | kein Fehler im Ablauf; den vorgesehenen Weg ohne KI nutzen |
| „Analyse, Agent oder Befund wurde nicht gefunden oder bereits bereinigt.“ | Backend neu gestartet oder Fall nach 1 Stunde automatisch entfernt | Fall neu anlegen; Entwürfe künftig vorher herunterladen |
| „Ein Ressourcenlimit oder Modellbudget wurde erreicht.“ | Budget je Fall oder Warteschlange erschöpft | neuen Fall anlegen; Grenzen nur bewusst in `execution.yaml` ändern |
| „Die Anfrage überschreitet das zulässige Größenlimit.“ | Importdatei zu groß | kleinere Datei verwenden oder Bewertung im Formular eingeben |
| „Zeitlimit überschritten …“ oder Fehler nach dem Absenden | Netzwerk- oder Zeitproblem | zuerst „Ansicht erneut laden“; **nicht** blind erneut absenden |
| „Der lokale Modelldienst hat eine fehlerhafte Antwort geliefert.“ / „… ist momentan nicht verfügbar.“ / „Die Modellantwort hat zu lange gedauert …“ | KI-Dienst im Pilotbetrieb antwortet nicht korrekt | Pilot-Einrichtung prüfen; im Mock-Standard sollte das nicht vorkommen |
| Model Center zeigt „MOCK“ | Standardbetrieb mit simulierter KI | kein Fehler; echte Modelle brauchen den Pilotbetrieb |

Weitere technische Fehlerbilder: [Setup: Fehlerbehebung](docs/setup.md#fehlerbehebung-und-offline-abnahme).

## 14. Was ist fertig, was fehlt noch?

**Fertig (im Testsystem nutzbar und automatisch getestet):**

- gesamter Begutachtungsablauf mit Embargo, Erstfreigabe, Vergleich,
  Entscheidungen und Abschluss
- rein menschlicher Modus `MANUAL_ONLY`
- Importvorschau für Erstbewertungen (JSON, YAML, PDF, DOCX)
- versionierte Entscheidungen und Entscheidungsverlauf
- Zitatprüfung, Pflichtabdeckung, Eskalation, Gegenprüfung (mit Mock getestet)
- lokale Formalien-, Quellen- und Zahlenprüfungen
- Dokument-Sicherheitsprüfung mit Quarantäne
- TXT-/Markdown-Download des Gutachtenentwurfs
- geschützte Anzeige registrierter Original-PDFs
- Technikbereiche und das Evaluationslabor für die Kommandozeile

Beim letzten lokalen Gesamtlauf am 29.11.2026 bestanden **1095 automatische
Tests**. Nachweis: [Validierung](docs/validation.md).

**Vorbereitet, aber nicht praktisch nachgewiesen:**

| Funktion | Was fehlt |
|---|---|
| Pilot mit echten lokalen Ollama-Modellen | geprüfte und freigegebene Modelle, bestätigter Experimentkatalog, erfolgreicher Lauf |
| Optionaler vLLM-Pilot | Test auf echter GPU, Netzwerk- und Sicherheitsabnahme, geprüftes Modell |
| Sprache, Fundstellensuche, Zitierformat, PDF-Parser GROBID | eigene lokale Programme bzw. Daten und deren Prüfung |
| Hochschulbetrieb | Anmeldung, Netzwerk, Speicher und Freigaben der Hochschule |

**Noch nicht vorhanden oder bewusst gesperrt:**

- Verarbeitung echter, vertraulicher Arbeiten
- Hochschulanmeldung (SSO) und echte Trennung zwischen Benutzern; alle nutzen
  dieselbe Demo-Identität
- dauerhafte Speicherung und revisionssichere Archivierung
- KI-Diskussion über deine (geschützte) Bewertung
- KI-Punkte oder KI-Noten
- PDF-/Word-Export des Gutachtens
- Anzeige der Evaluationsberichte in der Oberfläche
- offizielle, freigegebene DHBW-Bewertungskataloge
- Recherche im Internet auf Basis des Dokuments
- reale Magnitude-Engine-/GPU-/Netzwerkabnahme (optionaler PUBLIC-Adapter ist eingebaut)

Eine Übersicht aller Sperren steht unter
[Produktionsblocker](docs/security/production_readiness.md).

## 15. Forschung und Messungen

ThesisHounds ist auch ein Forschungsprojekt. Es soll zeigen, welcher Aufbau
einer KI-Prüfung sinnvoll ist.

- Das **Agent Control Center** zeigt technische Experimente A–D mit verschiedenen
  KI-Aufbauten: A einzelner Auftrag, B feste Agenten mit einem Modell, C feste
  Agenten mit mehreren Modellen und Gegenprüfung, D dynamische Agenten mit
  Gegenprüfung. Diese Experimente sind vom Begutachtungsablauf getrennt und
  können dessen gesperrte Ergebnisse nicht abrufen.
- Das **Evaluationslabor A–E** läuft über die Kommandozeile. Es vergleicht
  Aufbauten unter gleichen Bedingungen. Man kann einzelne Bausteine gezielt
  abschalten (ohne Fundstellensuche, ohne Zusatzprüfungen, ohne Gegenprüfung).
  So misst man ihren Einfluss. Das nennt man **Ablation**.
- Kennzahlen wie Präzision oder Halluzinationsrate bleiben leer, solange keine
  von Menschen geprüften Referenzbefunde vorliegen. Es werden keine Zahlen erfunden.
- Mock-Ergebnisse zeigen nur, dass die Technik funktioniert. Sie sagen nichts
  über die wissenschaftliche Qualität einer echten KI.

Details: [Evaluation](docs/evaluation.md), [Ablationen](docs/evaluation/ablation_studies.md).

## 16. Kleines Glossar

| Begriff | Erklärung |
|---|---|
| **Agent** | ein einzelner, eng begrenzter KI-Prüfauftrag mit fester Rolle, z. B. „prüfe die Methodik“ |
| **API** | Schnittstelle, über die Programme miteinander sprechen; hier zwischen Oberfläche und Backend |
| **Backend** | der Teil im Hintergrund, der Regeln prüft und Daten verwaltet |
| **Befund** (*Finding*) | ein einzelner KI-Vorschlag zu einem Kriterium, mit Beleg |
| **Container** | abgeschlossene „Kiste“, in der ein Programmteil mit allem Nötigen läuft |
| **Docker / Docker Compose** | Programm zum Starten von Containern / zum gemeinsamen Starten mehrerer Container |
| **Embargo** | KI-Ergebnisse sind gespeichert, aber bis zur Freigabe unsichtbar |
| **Engine** (Inferenz-Engine) | Programm, das ein KI-Modell ausführt, z. B. Ollama oder vLLM |
| **Frontend / Oberfläche** | der Teil, den du im Browser siehst |
| **Gateway** (LLM-Gateway) | einzige kontrollierte Verbindung zwischen Programm und KI-Modell |
| **Gegenprüfung** | ein Modell eines anderen Herstellers versucht, einen Befund zu widerlegen |
| **GPU** | Grafikkarte; beschleunigt KI-Modelle stark |
| **Image** | Vorlage, aus der Docker einen Container startet |
| **JSON / YAML** | streng gegliederte Textformate, die Programme sicher lesen können |
| **Katalog** | Liste der Bewertungskriterien |
| **Konflikt** | Modelle oder Belege widersprechen sich; bleibt bis zu deiner Entscheidung sichtbar |
| **LLM** / Sprachmodell | KI, die Text versteht und erzeugt |
| **localhost / Port** | „dieser Rechner“ / Türnummer eines Programms auf dem Rechner |
| **Mock** | simuliertes Modell für Tests; Ergebnisse sind fachlich nicht aussagekräftig |
| **Pilot / Pilotbetrieb** | kontrollierter Test mit echten lokalen KI-Modellen und geprüften öffentlichen PDFs; braucht vorher Freigaben |
| **Prompt** | die Anweisung bzw. der Text, den ein KI-Modell erhält |
| **Prompt Injection** | versteckte Anweisungen im Dokument, die eine KI manipulieren sollen |
| **Provenance** | Herkunftsnachweis: welches Modell, welcher Prompt, welcher Dokumentstand |
| **Prüfsumme** (SHA-256) | digitaler Fingerabdruck einer Datei; zeigt jede Änderung an |
| **`PUBLIC` / `RESTRICTED`** | Schutzklassen; menschliche Bewertungen sind immer `RESTRICTED` |
| **RAM** | Arbeitsspeicher; wird beim Neustart geleert |
| **Sperrvermerk** | Hinweis auf vertraulichen Inhalt; solche Dokumente werden nicht verarbeitet |
| **Token** | kleines Textstück (etwa ein Wortteil), in dem KI-Modelle rechnen |

---

[README](README.md) · [Bedienablauf](docs/frontend/review_workflow.md) ·
[Einrichtung](docs/setup.md) · [Verifizierter Stand und Grenzen](docs/validation.md) ·
[Architektur](docs/architecture.md)
