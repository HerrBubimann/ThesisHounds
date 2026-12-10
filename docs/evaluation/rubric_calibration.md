# Kalibrierung und Bewertungsstabilität

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Ankerfreie Bedingungen entfernen jetzt auch Ankerreferenzen aus Interpretationen. Beschädigte Kontextkonfiguration ergibt pro Bedingung einen sicheren Fehlerstatus und keine Modellaufrufe.
<!-- /documentation-review -->

Implementierung: `evaluation/academic_calibration.py`, `evaluation/lab.py` und
`assessments/rubric_understanding.py`. Methodische Referenz ist
[AutoRubric, aktuelle Fassung v3](https://arxiv.org/html/2603.00077v3).
Es wurde keine AutoRubric-Dependency oder fremder Judge eingebaut.

Der vorhandene Architekturcode A–E bleibt unverändert: Batchprompt, kriterienweise
Einzelmodell-/Mehrmodellvarianten und die bestehenden Ergänzungs-/Verifikationsvarianten.
Die A–E-Bezeichnung des neuen Arbeitsauftrags ist deshalb **keine rückwirkende Umbenennung**.
Der neue Parameter `methodology_conditions` vergleicht auf identischem D-Kern:

1. `catalog`: vorhandene Kriterien, ohne zusätzliche Interpretation im Prompt.
2. `rubiscot`: fachlich freigegebenes Kriterienverständnis und Erwartungsdokumente.
3. `anchors`: derselbe Kontext plus freigegebene qualitative Kalibrierungsbeispiele.

Zwei bis drei Bedingungen, gleiche Dokumente/Kriterien/Modelle/Budgets, mehrere Wiederholungen.
Gleichzeitige Änderungen von Planung, Ablation oder Textvariation werden für diesen Vergleich
abgewiesen. Die Konsistenzaggregation trennt Methodikbedingungen und vermischt keine
Wiederholungen unterschiedlicher Maßstäbe. Fehlende Erwartungen/Anker erzeugen fehlgeschlagene
Versuchszeilen statt eines angeblichen RubiSCoT-Ergebnisses.

Ankerlabels: CONVINCING, PARTLY_CONVINCING, SUBSTANTIAL_WEAKNESSES,
NOT_ASSESSABLE und NOT_APPLICABLE. Das sind **inoffizielle qualitative Forschungslabels**,
keine DHBW-Skala und keine automatische Notenumrechnung. Ein Anker enthält Kriteriumsbezug,
freigegebenen Beispieltext mit Hash, Quell-Dokumenthash, Begründung und Kalibrierungssplit.
Im normalen Assessment werden Anker nicht automatisch als Few-Shot-Daten verwendet.

Interpretationsfelder dürfen keine freien Ankertexte aufnehmen: Ankerreferenzen müssen
auf freigegebene IDs desselben Kriteriums zeigen und werden ohne `include_anchors`
entfernt. Das betrifft sowohl das Modellprompt als auch die neue Kriterien-Vorabansicht.
Defekte oder mehrdeutige Kontextdateien erzeugen pro Labbedingung einen sicheren
Fehlerstatus; der Vergleich bricht nicht mit einem rohen Konfigurationsfehler ab und
weicht nicht auf andere Standards aus. Für diese Bedingung werden keine Modelle aufgerufen.

`CalibrationPartition` bindet vor Evaluation das Protokoll, die vollständigen
Kalibrierungs-/Testdokumenthashes und den Ankersatzhash. Überschneidungen sind verboten,
auch wenn Dateinamen verschieden sind. Jeder Anker muss aus dem Kalibrierungssplit stammen;
Auswertung außerhalb des eingefrorenen Testsets und nachträgliche Ankeränderungen scheitern
vor Inferenz. Eine Erklärung `frozen_before_evaluation` ist eine Operatorerklärung,
kein unabhängiger Zeitstempelbeweis. Das Protokoll muss extern dokumentiert freigegeben werden.

Beispiel für einen freigegebenen späteren Versuch (aktuell blockiert):

```powershell
$env:PYTHONPATH = 'backend'
.venv/Scripts/python.exe -m app.evaluation.lab --architectures D --repeats 3 --methodology-conditions catalog rubiscot anchors --calibration-partition C:/approved-study/splits.json --output-dir reports/calibration
```

Ohne genehmigte Konfiguration ist ein Fehlschlag hier beabsichtigt.
CI nutzt nur synthetische Beispiele und synthetische Operatoridentitäten; keine echten
Expertenanker werden erfunden. Der Integrationstest verwendet ausdrücklich größere
synthetische Kontextkapazität, keine gemessene reale Modellfähigkeit.

Auswertung: Finding Precision/Recall nur mit fachlich adjudizierten Referenzen;
unberechtigte Kritik, Belegtreue und semantische Belegstützung separat; Wiederholbarkeit,
Kriterienübereinstimmung/-streuung, neue korrekte Befunde, menschlicher Prüfaufwand,
Laufzeit, Tokens und Ressourcen. Vorhandene Lab-/Review-Session-Metriken werden wiederverwendet.
Kein Optimieren auf einen einzigen Gutachter; Mehrfachreferenzen und Gegenbelege erhalten.

**Wissenschaftlicher Ergebnisstand:** keine echten freigegebenen Anker, kein Testkorpus,
keine lokale Inferenzstudie. Es gibt keinen empirisch nachgewiesenen Stabilitätsgewinn.
Die synthetischen Läufe zeigen nur getrennte Ausführung, Freigabe- und Splitverträge.
