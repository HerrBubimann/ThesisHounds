# Mehrere unabhängige menschliche Referenzen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Nichtanwendbare oder nicht beurteilbare Kriterien dürfen keine künstlich geordneten negativen Werte erzeugen. Das Erstbewertungsformular erfasst diese Fälle nun ausdrücklich.
<!-- /documentation-review -->

`InterraterStudy` und `ReferenceRating` in `evaluation/academic_calibration.py` ergänzen
das vorhandene HumanReferenceSet. Dieses bleibt als adjudiziertes Referenzinterface
für Precision/Recall bestehen. Die neue Studie bewahrt unabhängige Urteile vor der
Adjudikation statt sie zu einem scheinbar fehlerfreien Goldlabel zusammenzufassen.

Jede Bewertung bindet Dokumenthash, Kriterium, pseudonymen Gutachtercode, Skalenwert,
fachliche Begründung, Originalreferenzen und erklärte Unabhängigkeit vor KI-Anzeige.
Je Dokument/Kriterium/Gutachter ist genau ein unabhängiges Urteil zulässig.
Adjudikationsnotizen und ungelöste Differenzen werden daneben dokumentiert, nicht
in die Ursprungsbewertungen hineingeschrieben. Identität und Unabhängigkeit sind in
diesem Offlinevertrag Operatorerklärungen, nicht durch SSO/Versuchskontrolle bewiesen.

| Design / Skalenniveau | Implementierung / Auswahl |
|---|---|
| zwei Gutachter, nominale Kategorien | Cohen-Kappa mit ungegewichteter Diskrepanz; Kategorien vorab fixieren |
| zwei Gutachter, geordnete Stufen | quadratisch gewichtetes Kappa im Bericht; Hilfsfunktion unterstützt auch lineare Gewichte; Designwahl vorab begründen |
| mehrere Gutachter / fehlende Urteile, nominal | Krippendorffs nominales Alpha mit Coincidence-Gewichtung; nur Einheiten mit mindestens zwei Urteilen |
| geordnete Skala, mehrere Gutachter | paarweises gewichtetes Kappa verfügbar; ordinales Alpha hier nicht implementiert, kein nominales Alpha als Ersatz ausgeben |
| echte Intervallskala / geeignetes Raterdesign | ICC separat nach absoluter Übereinstimmung/Konsistenz, fixed/random und single/average auswählen; derzeit explizit nicht berechnet |

Referenzen: [Cohens Kappa und Gewichtungsdefinition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html),
[Krippendorff, Berechnung von Alpha](https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf).
Produktiv wird keine neue Statistikdependency benötigt. Handrechenfälle prüfen perfekte
Übereinstimmung, systematischen Widerspruch, unbalancierte Marginalen und fehlende Werte.

Der Bericht trennt Kriterien, nennt Dokumentzahl, Ratingzahl, fehlende und gepaarte
Urteile sowie Gutachterpaare. Für Kappa: reproduzierbarer Bootstrap auf Dokumentebene,
95-%-Perzentilintervall nur ab fünf Paaren und hinreichend vielen nichtdegenerierten
Replikationen. Stichproben unter fünf, konstante Marginalen und fehlende Daten erhalten
`None`/expliziten Unsicherheitsstatus. Kein künstliches Kappa=1 bei undefinierter Varianz.
Das nominale Alpha wird ohne Konfidenzintervall ausgegeben; eine Unsicherheitsanalyse
dafür ist weiter offen. Kleine Stichproben erlauben keine allgemeine Reliabilitätsaussage.

NOT_APPLICABLE und NOT_ASSESSABLE sind keine implizit geordneten Qualitätsstufen:
im Reliabilitätsdatensatz als fehlender Wert mit Begründung führen oder ein vorab
eigenständig begründetes nominales Anwendbarkeitsdesign verwenden.
ICC wird nicht auf qualitative Kategorien oder die DHBW-Notenskala erzwungen.

Aktuell existieren ausschließlich synthetische Rechen-/Vertragstests. Es wurden keine
menschlichen Referenzbewertungen erhoben oder aus Modellantworten konstruiert.
Studienfreigabe, mehrere Fachgutachter und unabhängige deutschsprachige Referenzen fehlen.
