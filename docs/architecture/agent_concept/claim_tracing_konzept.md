# ThesisHounds – Baustein „Claim-Tracing“

Version 0.1-entwurf · Stand 10.12.2026 · Teil der qualitativen KI-Schicht (Schicht 2) · **Entwurf, nicht freigegeben**

---

## 1. Kurzdefinition

Claim-Tracing verfolgt die zentralen Aussagen einer Arbeit **rückwärts bis zu ihrer Grundlage**. Die KI liest Fazit und Ergebnisteil und zerlegt sie in einzelne Aussagen (Claims). Für jede Aussage sucht sie dann selbst: Worauf stützt sich das? Und ist das, was dort steht, stark genug für das, was am Ende behauptet wird?

Das Ergebnis ist eine **Belegkarte**. Sie zeigt jede Aussage mit ihrer Belegkette und ihrem Status und, wo nötig, einen konkreten Hinweis für das Gutachten.

> **Leitfrage:** Ist das, was die Arbeit am Ende behauptet, durch das gedeckt, was sie vorher gezeigt hat?

**Was Claim-Tracing nicht ist:**
- keine Faktenprüfung gegen Weltwissen (ob eine Aussage objektiv wahr ist)
- keine Note, kein Tendenzvorschlag

Claim-Tracing prüft die **innere Tragfähigkeit** der Argumentation.

---

## 2. Einordnung

| Aspekt | Einordnung |
|---|---|
| Schicht | Schicht 2 (qualitative Agenten), Kern der vom Dozenten geforderten „Sachlichen Analyse“ |
| Gutachtenbogen | vor allem **2.3** (schlüssige Umsetzung, logisch konsistente Argumentation); außerdem **2.2** (trägt die Datenbasis?), **2.6** (Verallgemeinerung vs. genannte Grenzen), **3.1/3.3** (stützt sich eine Aussage nur auf Literatur oder auf eine interessengeleitete Quelle?) |
| Verbindung zu Schicht 1 | Kann die Prüffragen 2.3-K1, 2.3-K4 und 2.3-E3 vorbefüllen (offene Entscheidung CT-03) |
| Globale Regeln | Verdeckt bis zur Freigabe (G11); Anweisungen in der Arbeit sind Daten (G10); keine Tendenz, keine Punkte (G1) |

---

## 3. Begriffe

### 3.1 Claim

Ein Claim ist eine **einzelne, prüfbare Aussage** der Arbeit über ein Ergebnis, eine Bewertung oder eine Empfehlung. Ein Satz kann mehrere Claims enthalten. Diese werden getrennt („atomar“).

| Claim-Typ | Beispiel | Erwartete Grundlage |
|---|---|---|
| **Antwort** | „Die Forschungsfrage lässt sich damit bejahen …“ | Ergebniskapitel, das die Frage bearbeitet |
| **Ergebnis** | „Die Interviews zeigen, dass …“ | eigene Erhebung oder Analyse mit beschriebener Methode |
| **Bewertung** | „Tool A ist am besten geeignet.“ | Bewertung mit Kriterien (z. B. Nutzwertanalyse) |
| **Kausal** | „X führt zu weniger Fehlern.“ | Vergleich oder Messung, nicht nur Meinung oder Korrelation |
| **Empfehlung** | „Das Unternehmen sollte … einführen.“ | Ergebnis und Bewertung, aus denen sie folgt |
| **Verallgemeinerung** | „Das ist auf die Branche übertragbar.“ | Daten über den Einzelfall hinaus oder Literatur |
| **Beitrag** | „Diese Arbeit entwickelt erstmals …“ | Abgrenzung zu bestehenden Lösungen (vgl. 2.4/2.5) |

**Ausdrucksstärke:** Jeder Claim bekommt eine Stärke. Sie wird später mit der Stärke des Belegs abgeglichen.

| Stärke | Typische Signalwörter |
|---|---|
| stark | „beweist“, „zeigt eindeutig“, „immer“, „alle“, „generell“ |
| mittel | „zeigt“, „führt zu“, „ist geeignet“ |
| vorsichtig | „deutet darauf hin“, „im untersuchten Fall“, „könnte“ |

### 3.2 Beleg und Belegkette

Eine Belegkette endet bei einem von vier **Grundtypen**:
- **Eigene Daten:** Erhebung, Messung oder Analyse der Arbeit
- **Literatur:** Quellenverweis
- **Praxisinformation:** internes Dokument, Expertengespräch
- **Herleitung:** logische Folgerung aus anderen Claims, die selbst belegt sind

**Kette:** Fazit-Claim → Stelle im Ergebnisteil → deren Grundlage (Methode, Daten, Quelle). Die Kette hat höchstens **3 Schritte**.

### 3.3 Trace-Status

Jeder Claim bekommt einen **Hauptstatus**. Weitere Auffälligkeiten erscheinen als Nebenhinweise. Bei mehreren Befunden gilt diese Priorität: widersprochen > neu im Fazit > ungedeckt > überdehnt > nur übernommen > teilweise gedeckt > gedeckt.

| Status | Bedeutung | Relevanz fürs Gutachten |
|---|---|---|
| **gedeckt** | Belegkette vollständig, Stärke passt | Stärke |
| **teilweise gedeckt** | Der Beleg trägt nur einen Teil der Aussage | Hinweis |
| **überdehnt** | Die Aussage ist stärker oder breiter als die Grundlage (z. B. 3 Interviews → „die Branche“) | wichtiger Hinweis |
| **nur übernommen** | Die Aussage tritt als eigenes Ergebnis auf, die einzige Grundlage ist aber Literatur | Hinweis |
| **neu im Fazit** | Das Thema der Aussage kommt vorher in der Arbeit nicht vor | wichtiger Hinweis |
| **widersprochen** | Eine Stelle der Arbeit sagt etwas anderes (z. B. das eigene Grenzen-Kapitel) | wichtiger Hinweis |
| **ungedeckt** | Das Thema wird behandelt, aber keine Stelle stützt die Aussage | wichtiger Hinweis |
| **nicht prüfbar** | Die Grundlage liegt z. B. im gesperrten Anhang, oder der Text ist nicht extrahierbar | Info an die Gutachter:in |

---

## 4. Ablauf (Agent-Graph in LangGraph)

```
[0 Vorbereitung] → [1 Claim-Extraktion] → für jeden Claim:
      [2 Suchplanung] → [3 Suche] → [4 Beleg-Prüfung] ⇄ [5 Rückverfolgung]
                                          ↓
                                 [6 Gegenprüfung]
                                          ↓
→ [7 Verifikation] → [8 Stabilität über mehrere Läufe] → [9 Bericht]
```

Die **agentischen, kreativen Schritte** sind 2 (Suchplanung), 5 (Rückverfolgung) und 6 (Gegenprüfung). Hier entscheidet die KI selbst, wo sie sucht und wonach.

| Nr. | Schritt | Wer | Was passiert | Ergebnis |
|---|---|---|---|---|
| 0 | Vorbereitung | Regel | Arbeit in Kapitel und Absätze mit Seiten zerlegen (bestehende Pipeline). Forschungsfrage, Teilfragen und Ziel aus der Einleitung übernehmen. Sicherheitscheck nach G10. | Strukturierte Arbeit |
| 1 | Claim-Extraktion | KI | Fazit, Zusammenfassung und Handlungsempfehlungen in atomare Claims zerlegen: Wortlaut-Zitat, Seite, Typ, Stärke, Bezug zur Teilfrage. Dubletten zusammenführen. Höchstens N Claims (Vorschlag: PA 10, BA 15); Vorrang haben Antwort-, Empfehlungs-, Verallgemeinerungs- und Kausal-Claims. | Claim-Liste und **FF-Abdeckung** (Teilfrage ohne Antwort-Claim → eigener Befund) |
| 2 | Suchplanung | KI | Für jeden Claim überlegt der Agent selbst: Welche Art Beleg müsste es geben (je nach Typ)? In welchen Kapiteln steht er vermutlich (laut Inhaltsverzeichnis)? Welche Suchbegriffe und Synonyme passen? | Suchplan je Claim |
| 3 | Suche | Regel + Embedding | Hybride Suche (Stichwort und semantisch) in den geplanten Kapiteln, k Kandidaten (Vorschlag 5). Findet sie nichts, wird die ganze Arbeit durchsucht. | Kandidaten-Stellen |
| 4 | Beleg-Prüfung | KI | Der Agent liest die Kandidaten und urteilt je Stelle: *stützt / stützt teilweise / widerspricht / irrelevant*, mit 1–2 Sätzen Begründung, und gleicht die Stärke ab. Der Prompt ist bewusst skeptisch: „Die Aussage gilt als ungedeckt, bis eine Stelle sie klar trägt.“ | bester Beleg und vorläufiger Status |
| 5 | Rückverfolgung | KI | Ist der beste Beleg selbst nur eine Behauptung im Ergebnisteil, geht der Agent eine Ebene tiefer zu Methode, Daten oder Quelle. Höchstens 3 Ebenen; Abbruch, sobald ein Grundtyp erreicht ist. | Belegkette |
| 6 | Gegenprüfung | KI | Gezielte Suche nach **Gegenstellen**: Einschränkungen im Grenzen-Kapitel, gegenteilige Zahlen, Ausnahmen. Besonders wichtig bei Verallgemeinerungs- und Kausal-Claims. | ggf. Status „widersprochen“ |
| 7 | Verifikation | Regel | Jedes Zitat wird per normalisiertem Textabgleich geprüft (bestehende Logik aus dem Kriterienkatalog), dazu die Seitenangaben. Schlägt die Prüfung fehl, wird der Status zu „nicht prüfbar“; es wird nie ein Beleg erfunden. | verifizierte Belegkarte |
| 8 | Stabilität | Regel | Die Schritte 1–6 laufen mehrfach (Vorschlag: 3 Läufe mit leicht variierten Prompts). Claims werden über die Läufe nach Ähnlichkeit zugeordnet. Ein Status gilt als **stabil**, wenn mindestens 2 von 3 Läufen übereinstimmen; sonst wird er als „unsicher“ markiert. | Belegkarte mit Stabilitätsangabe |
| 9 | Bericht | KI | Zusammenfassung für die Gutachter:in (siehe Abschnitt 5). | Bericht |

---

## 5. Ausgabe

### 5.1 Für die Gutachter:in (nach der Freigabe)

1. **Kurzfazit** (3–4 Sätze): Wie tragfähig ist die Argumentation insgesamt? Wo liegt die größte Lücke?
2. **Belegkarte:** eine Zeile je Claim, kritische Status zuerst.
   | Aussage (Zitat, S.) | Typ | Status | Belegkette | Begründung |
   |---|---|---|---|---|
3. **Top-Befunde** (höchstens 5), jeweils mit **Formulierungsvorschlag** für die Bemerkungen zu Block 2.
4. **Stärken:** Aussagen mit besonders sauberer Belegkette, damit das Gutachten nicht einseitig wird.
5. **Abdeckung der Forschungsfrage:** je Teilfrage *beantwortet / teilweise / nicht beantwortet*.
6. **Übergabe an den Baustein Kolloquiums-Fragen:** je kritischem Befund eine Rückfrage an die Studierende oder den Studierenden.

### 5.2 Kennzahlen (nur zur Information, keine Note)

Anzahl der Claims, Anteil „gedeckt“, Anzahl je kritischem Status, Anteil stabiler Befunde.

### 5.3 Datenformat (Skizze)

```json
{
  "claim_id": "C2",
  "zitat": "… sollte daher in allen Abteilungen eingeführt werden.",
  "seite": 31,
  "typ": ["Empfehlung", "Verallgemeinerung"],
  "staerke": "stark",
  "teilfrage": "TF2",
  "status": "widersprochen",
  "nebenhinweise": ["überdehnt"],
  "belegkette": [
    {"ebene": 1, "seite": 24, "kapitel": "5.2", "zitat": "…", "urteil": "stützt teilweise"},
    {"ebene": 2, "seite": 18, "kapitel": "4.1", "grundtyp": "eigene Daten"}
  ],
  "gegenstellen": [{"seite": 29, "kapitel": "6.2", "zitat": "…"}],
  "begruendung": "Die Daten stammen aus einem Team; Kapitel 6.2 schränkt die Übertragbarkeit selbst ein.",
  "formulierung": "Die Empfehlung … geht über die Datengrundlage hinaus …",
  "stabilitaet": "3/3",
  "verifiziert": true
}
```

---

## 6. Beispiel (synthetisch)

**Fazit, S. 31:** „Der Einsatz des KI-Chatbots senkt die Bearbeitungszeit im Kundenservice deutlich und sollte daher in allen Abteilungen eingeführt werden.“

**Schritt 1, Zerlegung in zwei Claims:**
- **C1** (Kausal, Stärke mittel): „senkt die Bearbeitungszeit deutlich“
- **C2** (Empfehlung + Verallgemeinerung, Stärke stark): „in allen Abteilungen einführen“

**Trace C1:**
- Suchplan: Vorher-nachher-Messung, vermutlich in Kapitel 5.
- Fund S. 24: „Im zweiwöchigen Pilot im Team Retouren sank die durchschnittliche Bearbeitungszeit von 9,1 auf 6,4 Minuten (n = 120 Tickets).“
- Rückverfolgung zur Methode S. 18 (Ticket-Export) → Grundtyp „eigene Daten“.
- **Status: gedeckt** (für das Pilotteam).

**Trace C2:**
- Suchplan: Analyse anderer Abteilungen oder Begründung der Übertragbarkeit → nichts gefunden.
- Gegenprüfung findet S. 29, Kapitel 6.2: „Die Ergebnisse beziehen sich nur auf das Team Retouren und sind nicht ohne Weiteres übertragbar.“
- **Status: widersprochen**, Nebenhinweis überdehnt.

**Formulierungsvorschlag:** „Die Empfehlung, den Chatbot in allen Abteilungen einzuführen (S. 31), geht über die Datengrundlage hinaus: Die Messung umfasst ein Team über zwei Wochen (S. 24), und Kapitel 6.2 schränkt die Übertragbarkeit selbst ein (S. 29).“

**Kolloquiums-Frage:** „Auf welcher Grundlage empfehlen Sie die Einführung in allen Abteilungen, obwohl Sie in Kapitel 6.2 die Übertragbarkeit selbst einschränken?“

---

## 7. Leitplanken

- **Nur interne Belege:** Der Status stützt sich ausschließlich auf Stellen in der Arbeit. Ob eine Aussage fachlich wahr ist, beurteilt die Gutachter:in.
- **Kein Status ohne Fundstelle:** „gedeckt“, „teilweise“, „überdehnt“ und „widersprochen“ brauchen verifizierte Zitate. Bei „ungedeckt“ und „neu im Fazit“ werden die durchsuchten Kapitel offengelegt (Belegart „bereich“).
- **„Ungedeckt“ heißt „nicht gefunden“, nicht „falsch“.** Formulierungen sind immer Hinweise zum Prüfen, keine Urteile.
- **Lieber drei echte Befunde als zehn halbe:** Präzision geht vor Vollständigkeit, weil Fehlalarme das Vertrauen der Gutachter:innen kosten.
- **Verdeckt bis zur Freigabe, keine Tendenz, keine Punkte.**
- **Gesperrter Anhang:** wird nur lokal verarbeitet; ist er ausgeschlossen, lautet der Status „nicht prüfbar“.
- **Laufzeit:** Je Claim fallen grob 4–8 Modellaufrufe an (Planung, Prüfung mit gebündelten Kandidaten, Rückverfolgung, Gegenprüfung). Bei 10 Claims und 3 Läufen sind das etwa 120–240 Aufrufe. Das muss auf der Uni-Ollama-Umgebung gemessen werden (TH-03/TH-04).

---

## 8. Evaluation (Bezug TH-16)

1. **Testarbeit mit eingebauten Fehlern:** In eine synthetische PA werden gezielt z. B. 2 ungedeckte, 2 überdehnte, 1 widersprochene und 1 im Fazit neue Aussage eingebaut, dazu mehrere saubere Aussagen. Gemessen werden:
   - **Trefferquote:** Wie viele eingebaute Fehler werden gefunden?
   - **Fehlalarme:** Wie viele saubere Aussagen werden als kritisch markiert?
   - **Stabilität:** Gleiche Befunde über mehrere Läufe?
2. **Abgleich mit Gutachter:innen:** Eine Gutachter:in markiert unabhängig fragwürdige Aussagen; das Ergebnis wird mit der Belegkarte verglichen.
3. **Demo-Tauglichkeit:** Das Beispiel aus Abschnitt 6 eignet sich als durchgängiger Showcase.

---

## 9. Offene Entscheidungen im Team

| ID | Frage | Vorschlag |
|---|---|---|
| CT-01 | Wie viele Claims höchstens je Arbeitstyp? | PA1/PA2: 10, BA: 15 |
| CT-02 | Nur das Fazit als Startpunkt oder auch die Ergebniskapitel? | Zunächst nur Fazit und Handlungsempfehlungen |
| CT-03 | Soll Claim-Tracing die Checklistenfragen 2.3-K1, 2.3-K4 und 2.3-E3 vorbefüllen? | Ja, damit keine doppelte Logik entsteht |
| CT-04 | Wie viele Stabilitätsläufe, gemessen an der Laufzeit? | 3, sonst 2 |
| CT-05 | Modellaufteilung: kleines Modell für die Extraktion, größeres für die Beleg-Prüfung? | Im Modelltest (TH-04) prüfen |
| CT-06 | Werden „unsichere“ Befunde angezeigt? | Ja, aber eingeklappt und klar markiert |
