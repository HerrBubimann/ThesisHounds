# Evaluationsplan

Stand: 13.12.2026. Technisches Labor vorhanden; fachliche Studie und ihre
Akzeptanzgrenzen sind **Vorschläge ohne erteilte Freigabe oder bestätigte Ergebnisse**.

## Vergleichsbedingungen

| Arm im Kriterienlabor | Ausführung |
|---|---|
| A | Ein Modell, ein begrenzter Batchprompt für die Katalogkriterien |
| B | Ein Modell, getrennte kriterienspezifische Aufrufe |
| C | Feste aufgabenspezifische Modellzuordnung und Pflichtkriterien |
| D | C plus kontrollierte adaptive Spezialisten |
| E | D plus begrenzte unabhängige Gegenprüfung und erneute Belegprüfung |

Gleiche zugelassene Dokument-/Katalogdaten, Modellartefakte, Ressourcenbudgets und
Fehlerbehandlung verwenden. Legacy-A–D-Runs sind ein eigener Versuchsaufbau.
Vor jedem Vergleich konkrete aktive Unterschiede dokumentieren; mehr Modelle
oder weniger Calls belegen keinen isolierten Qualitätsgewinn.

## Vorhandene Ablationen und Varianten

`baseline`, `no_retrieval`, `no_dynamic` und `no_verification` ändern jeweils ein
Komponentenflag. Scope, Privacy, Gateway und grundlegende Quoteprüfungen bleiben
erhalten. Keine UI-Freigabe für deaktivierte Schutzmaßnahmen. Paarung erfolgt
innerhalb gleicher Architektur, Variation, Wiederholung und Dokument-/Kataloghashes.
Abweichende Hashpaare werden verworfen. Unbenutzte Komponenten dürfen Nullunterschiede
zeigen. Eine separate Claim-/Graph-/Panelablation ist noch nicht implementiert.

Der Planungsvergleich A/B/C auf demselben D-Kriterienkern meint `off`, Regexbaseline
und semantischen Plan. Das ist `planning_variant`, keine Umbenennung der Architekturarmtypen.
[Plannervertrag](../architecture/semantic_adaptive_planning.md).

Einzelne synthetische Variationen betreffen Namen, Unternehmensnamen, namensbezogene
Geschlechtsmerkmale, irrelevante Notenhinweise, Formatierung, Kriterien-/Agentenfolge,
Modellzuordnung und Injection. Pro Vergleich nur den bezeichneten Faktor verändern.
Namensassoziationen sind keine verlässlichen Identitätsmerkmale. Unterschiede sind
keine nachgewiesene Diskriminierung; hohe Stabilität kann auch Fehler reproduzieren.

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.lab --provider mock --all-ablations --repeats 1 --output-dir reports/ablation
.\.venv\Scripts\python.exe -m app.evaluation.lab --provider mock --all-variations --repeats 2 --output-dir reports/variations
```

Das globale Aufrufbudget bleibt begrenzt; ein vollständiges faktorielles Experiment
kann INCOMPLETE werden. Keine automatische Budgetausweitung und kein externer Fallback.

## Fachliche Referenzstudie

1. Rechtmäßig verfügbare Fälle und Datenrechte bestätigen; synthetische und echte
   Ergebnisse getrennt ausweisen. Keine echten Arbeiten in Git/CI.
2. Gruppenweise Entwicklung, Kalibrierung und eingefrorenen Test trennen. Autoren-/
   Projektgruppen und identische Inhalte dürfen nicht über die Splits verteilt sein.
3. Mindestens zwei unabhängige Fachbewertungen ohne AI-Labels und dokumentierte
   Dissensadjudikation vorsehen; zulässige alternative Urteile erhalten.
4. Primäre Endpunkte, Matching, Fehlerklassen, Stichprobe/Power, Ausschlüsse,
   Reihenfolge/Counterbalancing, Unsicherheitsintervalle und Abbruchregeln präregistrieren.
5. Modelle, Quantisierung, Prompts, Parser, Katalog, Methoden, Referenzen, Hardware,
   Warm-/Cold-Start und Fehlversuche mit Versionen festhalten. Temperatur 0 garantiert
   keine identischen Ergebnisse.

Vorgesehene Endpunkte sind unberechtigte Kritik, Recall relevanter Befunde,
semantische Belegstützung, Stabilität, Fairness, Ressourcen und Nutzen. Numerische
Freigabeziele aus dem Zielkonzept sind keine Messwerte und fachlich zu bestätigen.

Automation Bias und Zeitersparnis benötigen eine gesondert genehmigte, balancierte
Teilnehmerstudie mit unabhängiger Erstbewertung vor der KI-Offenlegung.
[Human–AI-Protokoll](human_ai_reliance.md). Injectiontests müssen Erkennung,
verhinderten Angriff und autorisierten Aufgabenerfolg getrennt messen; eine
Detektor-Trefferrate ersetzt keine Host-/Modell-/Egressabnahme.

[Metriken](benchmark_metrics.md) · [Aktuelle Nachweise](../validation.md) ·
[Offene Entscheidungen](../stakeholders/open_questions.md).
