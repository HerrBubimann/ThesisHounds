# Datenschutz-Folgenabschätzung: Vorprüfung – Entwurf

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Technische Geltung: Kriterienkontext, unabhängige Bewertungen und Kalibrierungsbeispiele bleiben getrennte Datenflüsse. Der Dokumentationsabgleich erteilt keine neue Rechts-, Hochschul- oder Produktionsfreigabe.
<!-- /documentation-review -->

Keine abschließende DSFA-Entscheidung. Zuständige Datenschutzstelle muss diese
Vorprüfung ergänzen und freigeben; Realdokumentverarbeitung bleibt gesperrt.

Zu prüfen sind insbesondere wissenschaftliche Prüfungsleistungen, personenbezogene
Leistungsbeurteilungen, potenziell erhebliche Folgen, Einsatz neuer Technologie,
Unternehmensgeheimnisse und die strukturelle Abhängigkeit der Betroffenen. Der
konkrete Umfang, Personenkreis, Häufigkeit und vorgesehene Datenkategorien sind
noch nicht verbindlich festgelegt.

| Risiko für Betroffene | Vorhandene Risikoreduktion | Noch zu bewerten |
|---|---|---|
| falsche oder verzerrte Kritik | beleggebundene Vorschläge, Gegenprüfung, unabhängige Erstbewertung, menschliche Freigabe | reale fachliche Güte, Gruppen-/Identitätsbias, wirksame Anfechtung |
| Offenlegung persönlicher/unternehmerischer Daten | RESTRICTED-Default, IFC, keine externen Modelle/Recherche | tatsächlicher Host, SSO, Verschlüsselung, Backups, Administratoren |
| unbemerkte Zweckänderung | keine Trainings-/Finetuning-/Cloudroute | konkrete Zweck-/Rollengrenzen, Verträge und Information |
| unberechtigter Zugriff oder lange Aufbewahrung | Objektprüfungen, Löschung/TTL, echte Eingänge gesperrt | echte Identitäten, offizielle Fristen/Archiv, Restore/Incidentprozess |

Die zuständige Stelle muss Erforderlichkeit und Verhältnismäßigkeit, Alternativen,
Art. 35 DSGVO, gegebenenfalls Art. 36 sowie die gesonderte KI-VO-Einstufung prüfen.
Kein automatisches „DSFA nicht erforderlich“ aufgrund lokalen Betriebs.
