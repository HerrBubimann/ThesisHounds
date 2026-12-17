# Datenschutz und Sicherheitsgrenzen

Stand: 15.12.2026. DEVELOPMENT mit synthetischen Daten und In-Process-Mock ist der
Standard. Kontrollierte PUBLIC-Piloten sind gesonderte Ausnahmen, keine Freigabe
vertraulicher Arbeiten oder produktiver Hochschulbewertungen.

## Verbindliche Grenzen

- Alle Modellaufrufe laufen durch `LLMGateway` und Policy. Keine externen Modelle,
  freien Netz-/Shelltools, modellgesteuerte Berechtigungserweiterung oder Cloudfallbacks.
- Unbekannte Klassifizierung wird RESTRICTED. Ableitungen, Chunks, Belege und Exporte
  behalten Fallbindung und höchste Schutzklasse; öffentliche Quelle bedeutet keine öffentliche Fragestellung.
- Unabhängige menschliche Erstbewertung, serverseitiges Embargo und ausdrückliche
  Freigabe gelten auch für Graph, Quellenchecks, Abdeckung und Verifikationsprotokoll.
- MANUAL_ONLY führt ohne KI-Jobs und Modellaufrufe zur menschlichen Entscheidung.
  Die KI vergibt weder Noten noch automatische K.o.-Urteile.
- Eine gefundene Injection ist ein Verdachtsfall für menschliche Prüfung, kein
  automatischer akademischer Vorwurf. Ein korrektes Zitat bestätigt keine Interpretation.

## Technische Kontrollen und ihre Grenzen

| Schutz | Implementierung | Verbleibende Grenze |
|---|---|---|
| Zugriff | Objektzuweisung, einzelne Rechte, keine vertrauten Client-Identitätsheader | Gemeinsame Demo-Identität; keine echte Hochschul-/Mandantentrennung |
| Offenlegung | Zentrale Releasepolicy, strikte Antwortprojektionen, no-store und Live-Integritätsprüfung | Hashes schützen nicht gegen bösartige Administratoren oder beliebigen Code im Backend |
| Modelle/Agenten | Provider-/Rollen-/Tool-/Dokumentbindung, Parent-Teilmengen und begrenzte Mandate | Reale Modell-/Hostisolation braucht eigene Abnahme |
| Netzwerk | Interne Compose-Netze, Loopback-Frontend, feste Ziele/IP-Pinning, keine Redirects oder Umgebungsproxies | Host, DNS/IPv6, Docker-Daemon und Browser gehören zur gesondert abzusichernden Vertrauensbasis |
| Dokumente | Kontrollierter PUBLIC-Eingang, Preflight, begrenzter Worker, Quarantäne und geprüfte Originalversion | Keine vollständige private OS-/OCR-/Bild-/Malwaresandbox |
| PDF-Upload | Exakte SHA-256-Betreiberfreigabe vor Parserstart, begrenzter Requestkörper, volatile Originalbytes, Vorschauhash und erneute Freigabe-/ACL-/Katalogprüfung vor Übernahme | Checkboxen erteilen keine Freigabe; kein vertraulicher Eingang oder öffentlich erreichbarer Uploadserver |
| Ressourcen | Aufruf-/Token-/Kontextlimits, begrenzte Queue, Timeouts und kontrollierter Abbruch | Keine bestätigte GPU-/Mehrprozess-/Produktionsskalierung |
| Inhalte und Logs | Generische Fehler, inhaltsarme Audits, kein Tracing/Training; Ignores, DLP und Build-Allowlist | Pfad-DLP erkennt keine beliebigen Geheimnisse im Quelltext; Hostlogs/Crashdumps separat prüfen |
| Lebenszyklus | RAM-Fälle, SQLite `:memory:`, TTL, Delete und Shutdown | Keine vollständige verschlüsselte Fall-Recovery, Backup-/Archivfreigabe oder physische Löschgarantie |

Dateibasierte SQLite-Tests prüfen additive Migration, Fall-FKs, Claims/Leases und
Ledger-Konflikte. Sie ersetzen weder Autorisierung noch dauerhafte Gutachtenhaltung.
Öffentliche Metadatensnapshots und Modellgewichte haben getrennte Lebenszyklen.

## Lokale Inferenz und Lieferkette

Mock, Ollama und optionale vLLM-/Magnitude-Piloten nutzen denselben Gateway.
Jeder echte Pilot verlangt passende lokale Ziele, geprüfte Artefakte, Lizenzen,
Katalog und explizite Policybindung. Modellname und Standort sind unterschiedliche
Registryeigenschaften. Ein Tag oder eine UI-Auswahl erzeugt keine Freigabe.

Provisioning läuft getrennt ohne Thesis-/Gutachtenspeicher; während einer Bewertung
werden keine Gewichte heruntergeladen und kein Remote Code aktiviert. Der ungenutzte
LangGraph-/orjson-Abhängigkeitsbaum ist aus den aktuellen Anwendungslocks entfernt.
Bestehende Umgebungen können Alt-Pakete behalten; saubere Installation aus Hash-Locks.

## Zuständige Detaildokumente

| Thema | Dokument |
|---|---|
| Datenklassen und Verarbeitung | [Klassifizierung](security/data_classification.md), [Privacy-Architektur](security/privacy_architecture.md), [Datenfluss](security/data_flow.md) |
| Zugriff und Human-First | [ACL](security/review_access_control.md), [Embargo](architecture/review_embargo.md) |
| Untrusted Dokumente | [PDF](security/pdf_security.md), [Prompt Injection](security/prompt_injection.md), [Sperrvermerk](security/sperrvermerk_policy.md) |
| Modell-/Netzgrenzen | [Lieferkette](security/model_supply_chain.md), [Netzisolation](security/network_isolation.md), [Caches](security/inference_cache_isolation.md) |
| Lokale Recherche | [Recherchegrenze](security/research_privacy.md) |
| Betrieb und Organisation | [Aufbewahrung](security/data_retention.md), [TOMs](security/technical_organizational_measures.md), [Vorfälle](security/incident_response.md) |
| Abnahme | [Bedrohungsmodell](security/threat_model.md), [Risiken](security/risk_register.md), [Produktionsvoraussetzungen](security/production_readiness.md) |
| Freigaben und Nachweise | [Offene Entscheidungen](stakeholders/open_questions.md), [Validierung](validation.md) |

Lokale Verarbeitung, Container und grüne Tests sind keine rechtliche oder
institutionelle Freigabe. Echte Arbeiten gehören nicht in Git, CI, Issues,
Screenshots oder externe Entwicklungsassistenten.
