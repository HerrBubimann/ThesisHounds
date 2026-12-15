# Komplementarität statt bloßer Übereinstimmung

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Zusätzliche Befunde bleiben unabhängig nach Richtigkeit, Relevanz und Neuheit zu adjudizieren. Die neue Standardsansicht enthält keine Fallbefunde und ersetzt diese fachliche Prüfung nicht.
<!-- /documentation-review -->

`ComplementarityFinding`/`complementarity_report` in `evaluation/academic_calibration.py`
erweitern die vorhandenen Qualitätsmetriken. Motivation sind die Originalstudien im
[Literaturreview](../research/literature_review.md), keine übernommene Wirksamkeitsbehauptung.

Jeder Befund bindet Dokument und Kriterium und erhält menschlich vergebene Herkunft
AI_ONLY, HUMAN_ONLY oder BOTH. Richtigkeit, Relevanz und Neuheit werden getrennt mit
True/False/ungeklärt markiert; Begründung, Originalbelege und wissenschaftliche
Gegenbelege bleiben erhalten. Hilfreiche Rückfragen und Verbesserungen des finalen
Gutachtens haben eigene optionale Labels.

Unabhängige fachliche Adjudikatoren dürfen nicht mit den angegebenen menschlichen
Quellgutachtern identisch sein. Diese Rollenangaben sind ein Offline-Forschungsvertrag,
keine automatische Prüfung tatsächlicher Identität oder Fachkompetenz.
Ein als korrekt adjudizierter Befund benötigt Originalreferenzen; deren Text-/Seiten-
und semantische Stützung muss fachlich geprüft werden. Der Aggregator behauptet keine
automatische Evidenzprüfung. Der bestehende Scientific Finding Quality Gate bleibt zuständig
für technische Fundstellen-/Kriterien-/Spezifitätsprüfungen im Assessment.

Als zusätzliche korrekte Erkenntnis zählt nur AI_ONLY + korrekt + relevant + neu + keine
Paraphrase. Ein BOTH-Befund oder eine Paraphrase kann nicht als neue KI-Erkenntnis markiert
werden. Neue unberechtigte Kritik und ausschließlich menschliche Befunde werden separat
gezählt. Ungeklärte Labels werden nicht als falsch oder richtig umgedeutet.
Die Zusammenfassung nennt Dokument-/Befundzahlen und offene Adjudikationen.

Für eine Studie zuerst menschliche Notizen und KI-Analyse getrennt einfrieren, dann
blind die Befundpaare einschließlich Gegenbelegen fachlich adjudizieren. Nach der
Diskussion zusätzlich Prüfzeit, neue Rückfragen und Qualität des endgültigen Gutachtens
erheben. Die Schlussnote bleibt menschliche Entscheidung; Übereinstimmung mit einem
einzigen Gutachter ist kein alleiniges Optimierungsziel.

Der Bericht ist deskriptiv und nicht kausal. Ein zusätzlicher richtiger Befund beweist
keine Zeitersparnis oder Verbesserung des gesamten Gutachtens. Es liegen keine echten
Expertenadjudikationen oder empirischen Komplementaritätsergebnisse vor; sämtliche
neuen Regressionen verwenden als synthetisch gekennzeichnete Daten.
