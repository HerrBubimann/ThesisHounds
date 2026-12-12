# Produktionsvoraussetzungen

Stand: 13.12.2026. **Produktiver Hochschulbetrieb und vertrauliche Arbeiten bleiben
gesperrt.** Standard ist DEVELOPMENT mit Mock und synthetischen Daten; kontrollierte
PUBLIC-Piloten besitzen eigene Voraussetzungen. Grüne Softwaretests sind keine
Datenschutz-, Hochschul-, Host- oder wissenschaftliche Freigabe.

## Erforderliche Nachweise

| Bereich | Vor Freigabe zu bestätigen |
|---|---|
| Recht und Verantwortung | Zweck, Rechtsgrundlage, Rollen, Prüfungsprozess, Unternehmensautorisierung und gegebenenfalls DSFA |
| Identität und Zugriff | Hochschul-SSO, Mandanten-/Fallzuweisung, Ausnahmezugriff und Administratorgrenzen |
| Speicherung | Verschlüsselte vollständige Fall-/ACL-/Release-Haltung, Schlüssel, Backups, Restore, Audit und Löschfristen |
| Parser und Dokumente | OS-/Malware-/Ressourcensandbox, OCR/Hidden-Content-/Bildgrenzen, Originalvorschau und Quarantäne |
| Netze und Inferenz | TLS/Identität, DNS/IPv6-/Host-Egress, Kontext-/Cache-/Scratchisolation sowie reale Lösch-/Neustarttests |
| Modelle | Lizenzen, exakte Artefakte, Lieferkette, freigegebene Engine und gemessene reale Qualität/Ressourcen |
| Bewertungsrahmen | Autoritative Profile, Arbeitstypen, menschliche Fragen, Regeln und fachliche Methodenfreigaben |
| Anwendung | Embargo-/MANUAL_ONLY-/Revisionsregressionen, Browser-/Barrierefreiheitsprüfung und sicherer Betrieb |
| Wissenschaft | Expertenreferenzen, definierte Matching-/Fehlerklassen, Bias-/Nutzenstudie und bestätigte Akzeptanzgrenzen |

## Bereits vorhandene technische Grenzen

ACL/IFC, strikte Verträge, lokale Provider-/Werkzeuggrenzen, geschlossene Recherche,
PDF-Preflight/Workerlimits, Quarantäne und explizite menschliche Entscheidungen sind
implementiert. SQLite-Claims, Migration, Hashbindung und Ledger-Prüfung sind getestet.
Der vollständige Fall bleibt dennoch flüchtig; Hashes sind keine signierte Archivierung.

Die ungenutzte LangGraph-/orjson-Abhängigkeitskette wurde aus den Anwendungslocks
entfernt. Der strikte Lock-Audit meldete danach keine bekannten Schwachstellen.
Das gilt weder als aktuelle Prüfung alter Images noch als Freigabe vorhandener
virtueller Umgebungen mit ungenutzten Alt-Paketen.
[Prüfstand](../validation.md), [ADR 012](../decisions/012-remove-unused-langgraph-json-dependencies.md).

Teilfreigabe, externe dokumentbezogene Recherche, Panel, visuelle Modelle und
automatische Noten-/K.o.-Urteile werden nicht durch Konfigurationsflags freigegeben.
Noch nicht erreichte Sicherheitsmodi verweigern den Start.

Für jeden offenen Punkt Zuständigkeit und prüfbaren Nachweis in der
[gemeinsamen Entscheidungsliste](../stakeholders/open_questions.md) festhalten.
[Bedrohungsmodell](threat_model.md) · [Risiken](risk_register.md) ·
[Technische/organisatorische Maßnahmen](technical_organizational_measures.md).
