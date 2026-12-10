# Navigation und Sitzungszustand

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Beim Verlassen und Wiederöffnen eines gespeicherten Erstbewertungsentwurfs bleiben Seiten-/Kapitelreferenzen und Beurteilbarkeit erhalten. Fallwechsel und Ablaufgrenzen werden nicht aufgeweicht.
<!-- /documentation-review -->

Der Einstieg ist das Dashboard. Der Arbeitsbereich enthält **Neue Begutachtung**,
**Meine Begutachtungen**, **Quellenprüfung** und **DHBW-Richtlinien**. Technik bleibt
unter einem eigenen aufklappbaren Bereich: Agent Control Center, Model Center,
Evaluation Lab, Security Center, Systemstatus, Einstellungen. Das Model Center zeigt
seit 29.11.2026 zusätzlich registrierte und aktive Engine, Modellfamilie,
Quantisierung, Engineversion, Endpunkt und den Ollama-/vLLM-/Magnitude-Status ohne
Messwerte; das Evaluation Lab zeigt vorhandene Engine-Messreihen oder einen leeren Zustand.

Die Navigation verwendet benannte native Buttons und `st.session_state.page`.
Keine Dokument-IDs, Notizen oder Modellprompts werden in Queryparameter geschrieben.
Der Backendfall wird über `assessment_id` gewählt. Beim Fallwechsel werden die
ausgewählte Beleg-ID und der Kriterienfilter zurückgesetzt. Formular-/Dokumentkeys
sind mit dem Fallpfad gebunden; eine Erstfreigabe-Checkbox gehört genau zu einem Fall.

Das Dashboard enthält ausschließlich ACL-gefilterte Backendmetadaten. Die Bezeichnung
„Meine“ bedeutet in DEVELOPMENT keine echte Benutzertrennung: Alle Browser verwenden
die gemeinsame synthetische Demo-Identität. Dies steht auch in der Sidebar.
Ergebnisinhalte sind vor Vergleichsfreigabe weder im Dashboard noch in der Quellenwahl.

Sitzungsentwürfe werden ausdrücklich gespeichert und bleiben nur im Arbeitsspeicher
der Streamlit-Sitzung. Kein localStorage, IndexedDB, zusätzlicher Dokumentcache oder
Dateispeicher. Einstellungen können diesen Sitzungsspeicher nach Bestätigung leeren;
das löscht keinen Backendfall. Die Falllöschung ist eine separate, bestätigte Aktion.
