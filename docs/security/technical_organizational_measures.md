# Technische und organisatorische Maßnahmen – Entwurf

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Technische Geltung: Kriterienkontext, unabhängige Bewertungen und Kalibrierungsbeispiele bleiben getrennte Datenflüsse. Der Dokumentationsabgleich erteilt keine neue Rechts-, Hochschul- oder Produktionsfreigabe.
<!-- /documentation-review -->

Dies ist eine technische Arbeitsgrundlage vom 27.11.2026, keine unterzeichnete
Vereinbarung, Prüfung oder rechtliche Freigabe. Diese Datei bündelt die Maßnahmen für Wissensbasis, Quellen und allgemeinen Betrieb.

| Kontrolle | Technische Umsetzung | Noch zugewiesene/zu bestätigende Organisation |
|---|---|---|
| Öffentliche Herkunft | manuell geprüfter Import, SHA-256, separate Original-/Versionsmetadaten | Kurator benennen, Rechte und zulässige Nutzung prüfen |
| Verbindlichkeit | Kandidatenstandard, separate hashgebundene Freigabebelege, Konfliktgate | Studiengang/Prüfungsamt müssen Gültigkeit/Kohorte verbindlich bestätigen |
| Zugriff | kein öffentlicher Datei-/Freigabe-HTTP-Endpunkt; private Bibliothek gesperrt | SSO, Rollen, Zuweisung und interne Kataloge abnehmen |
| Datenminimierung | lokale Quellenchecks, ein Quellenreviewkontext ohne menschliche Erstbewertung | Erforderlichen Mindestkontext mit Gutachtern prüfen |
| Weitergabe | keine Recherche-HTTP-Provider; Parser/IP-Pinning und internes Netz | Host-Egress inklusive DNS/IPv6/TLS abnehmen |
| Speicherung | öffentliche Bibliothek außerhalb Repo, exklusive Dateien, keine makro-/formelausführenden Importe | Verschlüsselung, ACLs, Backup-/Restoretest, sichere Aufbewahrung |
| Protokollierung | Importstatus/Zähler/Hash; Parser-/Validierungsfehler ohne Inhaltsausgabe | Audit-/Backupzugriff, Aufbewahrung und Incidentübung |
| Entwicklung | DOTX/XLTX zusätzlich ignoriert/DLP-gesperrt; nur synthetische/öffentliche Fixtures | Keine Originalarbeiten in IDE-Assistenten, PRs, Screenshots oder Cloudtests |
| Menschliche Kontrolle | Embargo auch für Formalien/Quellen; explizite Bestätigung/Ablehnung mit Revision | Bias-/Nutzungsstudie, Verantwortlichkeit der Schlussentscheidung |

Schlüsselverwaltung, Datenträgerverschlüsselung, Swap/Crashdumps und Modellserver-
Kontextisolation sind noch keine nachgewiesenen Eigenschaften dieses Repositorys.

## Allgemeine Betriebsmaßnahmen

Status: technischer Entwurf, keine unterzeichneten TOMs oder Datenschutzfreigabe.
Verantwortliche Rollen sind Vorschläge, keine erfolgten Benennungen.

| Ziel | Technisch geliefert | Noch organisatorisch / infrastrukturell erforderlich |
|---|---|---|
| Zutritt | keine Hardware-/Standortkontrolle in Software | Hochschulrechenzentrum, Zutrittskonzept, Dienstleisterkontrolle |
| Identität und Zugang | sichere Modi blockiert, keine selbst erfundenen Passwörter/Tokens | Hochschul-SSO, MFA nach Vorgabe, Joiner/Mover/Leaver, Break-glass |
| Zugriff | Objektzuweisung plus einzelne Berechtigungen, keine automatischen Admin-Inhaltsrechte | echte Identitäten, Mandantenspeicher, dokumentierte Zuweisung und Ausnahmeprüfung |
| Weitergabe | vier Klassen, IFC, externe Modelle/Recherche geschlossen, Defaultmock | Hostfirewall, DNS/IPv6, TLS-/mTLS-Identitäten und Abnahme |
| Eingabe | strikte Schemas, generische Fehler, feste synthetische Quellen und kontrolliert registrierte PUBLIC-Test-PDFs mit begrenztem Preflight/Worker | vollständige private OS-Parser-/Malwareabnahme und institutionelle Autorisierung |
| Nachvollziehbarkeit | technische lokale Auditmetadaten ohne Inhalte | unabhängige Auditintegrität, ACLs, Rotation und Aufbewahrungsfreigabe |
| Verfügbarkeit | Quoten, Timeouts, kontrolliertes Abbrechen; kein Cloudfallback | Hochschulbetrieb, Wiederanlauf-/Restoretest, Notfallplan |
| Trennung | scoped Agenten, getrennte Erstbewertungen, geschlossene Recherche | echte Tenant-/Hostgrenzen, getrennte Provisioning- und CI-Umgebung |
| Minimierung | begrenzte Kontexte/Artefakte, keine Trainings-/Finetuningroute | Kriterienkontexte, Anonymisierung nach Prüfung, Zweck-/Bedarfsfreigabe |
| Lebenszyklus | TTL, explizites Delete, Orphan-Cleanup | Archiv-/Prüfungsfristen, verschlüsselte Backups, Restore-Löschsperren |
| Verschlüsselung | keine eigene Kryptografie; TLS-Prüfung nicht abgeschaltet | Datenträger-/DB-/Backupverschlüsselung, KMS/HSM/Vault nach Vorgabe |
| Entwicklung | Ignores, Docker-Allowlist, DLP-Hook/CI, synthetische Canaries | Schulung: keine Arbeiten in GitHub, IDE-Assistenten, Tickets, Screenshots |
| Vorfälle | dokumentierter Ablauf ohne automatische Inhaltsmeldung | benannte Kontakte, Fristenprüfung, Übungen, Wiederanlaufgenehmigung |

Keine vertraulichen Daten für Training, Fine-Tuning, allgemeine Modellverbesserung,
öffentliche Benchmarks oder fremde Projekte. Jede neue Zweckbestimmung verlangt
eine gesonderte rechtliche und organisatorische Prüfung; sie wird hier nicht
technisch freigegeben. Für reale Inhalte bleiben sämtliche Produktionsblocker aktiv.
