# Versionierte Erwartungsdokumente

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Erwartungen sind vor der Erstbewertung einsehbar, Empfehlungen bleiben unverbindlich. Beispieltexte zur Kalibrierung werden in dieser Ansicht nicht ausgegeben.
<!-- /documentation-review -->

`AcademicContext` ergänzt die vorhandene DHBW-Mosbach-Knowledge-Base unter
`config/institutions/dhbw/mosbach/academic_context/`. Institutionelle Originalregeln
und deren Hierarchie verbleiben in `knowledge/registry.py`; die Kontextdaten ersetzen
keine amtlichen Quellen oder Konfliktfreigaben.

Jede Version bindet Profil-ID/-Version/-Hash, PA1/PA2/BA, Studiengang, Jahrgang und
explizit freigegebenes akademisches Niveau. Die API erzeugt Entwürfe für die vorhandenen
Profile. Sie kopiert kein PA1-Niveau nach PA2/BA und wählt keinen fremden Jahrgang als Fallback.
Für Wirtschaftsinformatik ohne Originalkatalog entsteht keine neue amtliche Bewertung.

Erwartungen referenzieren ein existierendes Kriterium und dessen Aspekt:
Eigenständigkeit, methodische Tiefe, Literaturarbeit, Nachvollziehbarkeit,
Argumentation, Evaluation oder Formalia. Jeder Eintrag besitzt Beschreibung, Quelle und
`CONFIRMED_CRITERION` oder `METHODOLOGICAL_RECOMMENDATION`.
Verbindliche Einträge müssen die referenzierte Kriteriumsquelle verwenden;
methodische Empfehlungen bleiben ausdrücklich unverbindlich.
Alle Einträge benötigen die fachliche Freigabe des gesamten versionierten Kontexts.

Offizielle Mosbacher Vorgaben haben Vorrang. Ein Kontext darf den offiziellen Katalog
nicht ersetzen oder dessen Gewichtung ändern. Aus studentischen Texten oder
Modellbehauptungen entstehen weder Erwartungsdokumente noch Freigaben.
Bei widersprüchlichen/mehrdeutigen freigegebenen Versionen stoppt die Auflösung und
fordert Operator-Reconciliation. Ein Profilhashwechsel macht den alten Kontext unbrauchbar.

Ausgeliefert sind ausschließlich Schema, Vorbereitung und sichere Freigabeschnittstelle.
Es gibt **keine fachlich bestätigten PA1-/PA2-/Bachelorerwartungen oder Bewertungsanker**.
Original-Kataloge, Studiengang-/Jahrgangsgültigkeit und autorisierte fachliche Bestätigung
bleiben `BLOCKED_BY_EXTERNAL_REQUIREMENTS`. Die bestehenden Kandidatenquellen sind
weiterhin Kandidaten; aus dem Brainstorming wird keine Hochschulanforderung abgeleitet.

Freigegebene Konfigurationen werden unabhängig von Arbeiten gespeichert. Fallbezogene
Snapshots bleiben im bisherigen flüchtigen Assessment-Speicher mit gleicher TTL.
Private Wissensbasis, SSO und dauerhaft auditierbare Akte bleiben gesonderte Produktionsblocker.
Tests prüfen Versionierung, Hash-/Katalog-/Scopeänderung, neue Kriterien, falsche Quellen,
unautorisierte Freigaben und den eingebetteten Ablauf bis zur Finalisierung.
