# Sicherheit, Datenschutz, Recht, Risiko & Compliance (Ground Truth)

> **Status & Geltungsbereich (Stand 16.12.2026 · Konsolidierte Ground Truth)**
> - **Aktiver Standardbetrieb:** `SECURITY_MODE=DEVELOPMENT` mit synthetischen Fixtures und deterministischem In-Process-Mock (`DemoProvider`). Kontrollierte `PUBLIC`-Piloten (`ollama`, optional `vllm`, optional `magnitude`) sind strikt getrennte Ausnahmepfade mit harten Zulassungsbedingungen.
> - **Produktionsstatus:** **Hochschul-Produktivbetrieb sowie jede Verarbeitung echter, personenbezogener, vertraulicher oder mit Sperrvermerk versehener Abschlussarbeiten bleiben strikt `BLOCKED`.**
> - **Rechtsprüfungsvorbehalt:** Die in Abschnitt 2 dokumentierten Rechtsquellen stammen aus einer technischen Vorprüfung vom **27.11.2026** (nicht am 10.12.2026 oder 16.12.2026 juristisch nachgeprüft). Lokaler Betrieb, Container-Isolation, grüne CI-Tests und menschliche Schlussentscheidungen ersetzen **keine** Rechts-, Datenschutz-, Prüfungsamts- oder Hochschul-IT-Freigabe.
> - **Konsolidierte Alt-Dokumente:** Dieses Dokument führt alle 24 bisherigen Sicherheitsdokumente (`docs/security.md` + 23 Einzeldateien unter `docs/security/`) verlustfrei zusammen und bereinigt veraltete Angaben (u. a. Entfernung von `langgraph`/`orjson` per ADR-012, alle **9** Docker-Compose-Varianten inkl. Magnitude, SQLite `:memory:`, OOXML-Grenzen, `MANUAL_ONLY` und `approve_rubric`).
> - **Verwandte Kanon-Dokumente:** [README.md](README.md) · [gesamtkonzept.md](gesamtkonzept.md) · [architektur_und_vertraege.md](architektur_und_vertraege.md) · [setup_und_betrieb.md](setup_und_betrieb.md) · [entwicklung_und_ci.md](entwicklung_und_ci.md) · [status_und_validierung.md](status_und_validierung.md) · [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md) · [evaluation_und_forschung.md](evaluation_und_forschung.md) · [AGENTS.md](../AGENTS.md)

---

## 1. Datenklassifikation, Information Flow Control (IFC), Retention & Sperrvermerk-Policy

### 1.1 Datenklassifikation & Information Flow Control (`backend/app/security/classification.py`)

Der verbindliche 4-stufige Code-Enum lautet streng geordnet:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

> **Wichtige Terminologie-Klarstellung (Code vs. Konzept-Kurzschrift):**
> `SPERRVERMERK` ist **kein** eigener Enum-Wert im Code. Sperrvermerke, NDAs, Geschäftsgeheimnisse, unbekannte/fehlende/falsch geschriebene Werte sowie das abgelöste Alt-Label `SYNTHETIC` fallen alle **fail-closed auf `RESTRICTED`** zurück. `SYNTHETIC` existiert ausschließlich als serverseitige Provenienz-Metadate (synthetische Server-Fixtures erhalten explizit `PUBLIC`; Client-Behauptungen werden niemals vertraut).

| Schutzklasse | Geltungsbereich & Beispiele | Zulässige Verarbeitung (IST) |
|---|---|---|
| **`PUBLIC`** | Unabhängig geprüfte öffentliche Publikationen, kuratierte Bibliografie-Metadaten, serverseitige synthetische Fixtures, öffentliche DHBW-Regeln/`AcademicContext` | Ausschließlich freigegebene lokale Dienste; **externe Cloud-/API-Verarbeitung bleibt auch für `PUBLIC` deaktiviert**. |
| **`INTERNAL`** | Nicht öffentliche Hochschulrichtlinien/Rubriken (z. B. internes Palleduhn-Original) | Nur autorisierte interne Hochschulumgebung; **strikt ausgeschlossen aus Git, CI, Docker-Images und `DEVELOPMENT`**. |
| **`CONFIDENTIAL`** | Unternehmensbezogene Abschlussarbeiten, personenbezogene Daten, Gutachtenentwürfe | Nur autorisierte interne Hochschulumgebung (**aktuell `BLOCKED`**). |
| **`RESTRICTED`** | Neue/unbekannte Arbeiten, Sperrvermerke, NDAs, Geschäftsgeheimnisse sowie **sämtliche freien menschlichen Eingaben, Diskussionen, Bewertungen, Importe, Sicherheitsentscheidungen und Mischberichte** (auch innerhalb synthetischer `PUBLIC`-Läufe!) | Erfordert freigegebene Sicherheitsumgebung und objektbezogene Zuweisung (**Produktivbetrieb `BLOCKED`**). |

**Verbindliche IFC- und Propagierungsregeln:**

1. **Maximum-Regel & Scope-Bindung:** `combine` bildet immer das Maximum; `InformationLabel.derive` erhält `analysis_id`, Quelldokument-IDs und höchste Klasse und **verweigert Zusammenführungen über Analysegrenzen hinweg**.
2. **Kein automatisches Herabstufen:** Fristablauf, Anonymisierung, Zusammenfassung oder UI-Bestätigung stufen eine Klasse **niemals** automatisch herab.
3. **Orthogonale Kontrollen:** Die Klasse `PUBLIC` (z. B. Kriterienkatalog oder Pilot-Paper) hebt **niemals** das serverseitige Ergebnisembargo auf; Standard-Leseansichten entfernen Kalibrierungsbeispiele vorab.
4. **Durchgängige Vererbung:** Die Schutzklasse und Analyse-/Dokument-IDs gelten unveränderlich für Dokumente, Prompts, Modellantworten, Befunde, Agenten, Exporte, DOI-Kandidaten, Zitatnennungen, unveränderliche Bibliografie-Einträge, lokale Text-Chunks sowie RAM-only Feature-Hash-Embeddings (kein globaler Cache, keine externe Embedding-API). Öffentliche Quellenmetadaten stufen eine vertrauliche Bibliografie niemals herab.
5. **Serverseitige Ausgabeklassifizierung:** Strukturierte Modellantworten tragen keine vertrauenswürdige Schutzklasse; der Server setzt die Klasse erst nach Schemavalidierung.
6. **Strikte Isolation des KI-Zweitprüfers:** Der unabhängige KI-Branch (`AISecondReviewer`) erhält **keinerlei** menschliche Erstbewertung (`RESTRICTED`) und sieht in `DEVELOPMENT` nur freigegebene `PUBLIC`-Fixtures oder registrierte öffentliche Pilot-PDFs.
7. **Betriebsmodus-Sperre (`Settings.security_mode`):** Nur `DEVELOPMENT` startet derzeit. `UNIVERSITY_SECURE`, `PUBLIC_RESEARCH`, `EXPERIMENTAL_PUBLIC` und `MODEL_PROVISIONING` scheitern **fail-closed** beim Start. Der freie `/chat`-Endpunkt ist auf ein festes `Test`-Signal begrenzt. `PolicyEngine` ist zwingender Adapter von `PrivacyPolicyEngine`; `REQUIRE_AUTHORIZED_APPROVAL` ist keine Benutzer-Einwilligung.

### 1.2 Datenfluss, Ephemeral RAM / SQLite `:memory:` Lifecycle & Löschgrenzen

```mermaid
flowchart LR
  subgraph Dev["Entwicklung & CI - nur synthetisch"]
    Git["Quellcode & gehashte Locks"] --> CI["Tests, DLP-Index- & Artifact-Canary-Gate"]
  end
  subgraph Private["Private Verarbeitungsgrenze - DEVELOPMENT"]
    Fixture["PUBLIC-Fixture oder registriertes Pilot-PDF"] --> Store["Dokumentenspeicher außerhalb des Repos"]
    Store --> Graph["SQLite :memory: Evidence Graph, Chunks & Feature-Hashes - nur RAM"]
    Graph --> Agents["AssessmentWorkflow / ExecutionEngine / LLMGateway"]
    Agents --> Policy["Policy, IFC, Tool-Firewall & Budgets"]
    Policy --> Mock["In-Process DemoProvider Mock - Default, 0 Netzwerk"]
    Policy -. "nur freigegebener PUBLIC-Pilot" .-> LocalLLM["Gepinnter lokaler Adapter: Ollama / vLLM / Magnitude"]
    Mock --> Findings["Serverseitig gelabelte Befunde - unter Embargo"]
    LocalLLM --> Findings
    Human["Menschliche Erstbewertung & Eingaben - RESTRICTED"] --> Review["Zugewiesenes Assessment, Embargo-Tor & Decision Ledger"]
    Findings --> Review
    Review --> Final["Menschliche Finalisierung & lokaler TXT/MD/HTML-Export - RESTRICTED"]
    Store --> Delete["TTL / DELETE / Orphan-Sweep / Shutdown"]
    Review --> Delete
    Policy --> Audit["Inhaltsfreie technische Audit-Metadaten"]
  end
  Browser["Browser - kein localStorage"] --> API["FastAPI ACL, Embargo released(), no-store, 1 MiB general / 30 MB approved PDF / 15 s"]
  API --> Review
  subgraph Public["Öffentliche Literaturgrenze"]
    Research["Geschlossenes ResearchGateway - kein HTTP-Client"]
    Sync["Getrenntes Public-Sync-Projekt - feste Dataset-IDs + SHA-256"] --> Snap["Read-only SQLite/FTS5-Snapshots"]
  end
  subgraph Provision["Getrenntes Online-Provisioning - thesishounds-provisioning"]
    Approval["Freigegebene Provenienz & voller Digest"] --> Pull["model-provisioner - nur inaktives Modell-Volume"]
    Pull --> Verify["Loopback-Digest-Prüfung & Teardown"]
  end
```

**Datenorte, Limits & Flüchtigkeitsvertrag (Stand 12.–20.12.2026):**

| Phase | Tatsächlicher Datenort, Grenzen & Garantien |
|---|---|
| **Eingabe & HTTP-Schutz** | Keine privaten Uploads; nur synthetische Fixture, registrierte `PUBLIC`-Pilot-PDFs, lokal begrenzte Import-Previews oder ein betreibergebundener Upload mit SHA-256-Freigabe für synthetische/öffentliche PDFs. Allgemeine API-Requests bleiben auf **1 MiB** und **15 s** Body-Lesezeit begrenzt; ausschließlich `/pdf-imports` akzeptiert bis zu **30.000.000 PDF-Bytes** (Base64-Rahmen gesondert begrenzt). Backend-/Modelladapter-Antworten bleiben auf **8 MB** begrenzt; Original-PDF-Abrufe sind separat auf **30 MB** begrenzt. |
| **Speicherung (RAM / `:memory:`)** | Der Live-Workflow nutzt SQLite strikt **im Arbeitsspeicher (`:memory:`)**: Evidence-Graph-Versionen, Spans, Entitäten, Relationen, Jobs, Verifikationsprotokolle, gespiegelte Entscheidungen, Erst-/Zweitbewertungen, Importe, Diskussionen und Entwürfe liegen flüchtig im RAM. Dateibasierte SQLite-Tests prüfen additive Migrationen, Composite-FKs, Leases und Ledger-Konflikte – sie stellen **keine Produktiv-Persistenz- oder Backup-Freigabe** dar. Legacy-Fixtures liegen als UUID-JSON **außerhalb des Repositories** (`tempfile.gettempdir()` bzw. konfigurierter externer Pfad). |
| **Weiterleitung & Puffern** | Default: null Netzwerk-Inferenz (`DemoProvider`). Optionale `PUBLIC`-Piloten (`ollama`, `vllm`, `magnitude`) laufen über dasselbe `LLMGateway` (niemals externe Cloud-APIs). vLLM-SSE-Streaming wird intern vollständig gepuffert und erst nach Validierung und Embargo-Freigabe sichtbar. `MANUAL_ONLY` startet null KI-Jobs oder Modellaufrufe. |
| **Zwischenspeicherung** | Begrenzte Run-/Assessment-/Agentenanzahl; fallbezogener flüchtiger UI-Entwurf; **kein Browser-`localStorage`**, kein geteilter externer Cache. Öffentliche SQLite-/FTS5-Referenz-Snapshots liegen getrennt und read-only. |
| **Protokollierung (Zero Content Logging)** | Ausschließlich fest definierte technische Audit-Metadaten (IDs, Status, Entscheidungen, Laufzeiten, Tokenzähler) – **keinerlei Dokument-, Prompt-, Zitat- oder Gutachteninhalte** in Logs oder Fehlermeldungen. Technische Audit-Metadaten werden nicht mit Dokumenten gelöscht; produktive Rotation, Integritätsschutz und Aufbewahrungsfristen sind offen. |
| **Quellcode- & CI-Schutz** | Strikte Trennung der Ablage außerhalb des Repos. `.gitignore` und `.dockerignore` (Allowlist-Prinzip) schließen u. a. Abschlussarbeiten sowie `DOTX`/`XLTX`-Vorlagen aus. `infrastructure/scripts/privacy_dlp.py` prüft sowohl den gesamten Git-Index (inkl. `git add -f`) als auch alle CI-Artefakte vor dem Upload fail-closed auf synthetische Canary-Marker (inkl. Base64-/Hex-Kodierung und Chunk-Grenzen). |
| **Löschung & Lebenszyklus** | **Legacy-Runs:** TTL nach Abschluss bzw. `DELETE /api/v1/runs/{id}` (bricht laufenden Task zuerst ab, löscht UUID-JSON außerhalb des Repos, Befunde, Kontext, Budget, Agenten, ACL). **Assessments:** TTL im Ruhezustand bzw. `DELETE /api/v1/assessments/{id}` bricht **ausschließlich den eigenen** KI-Task ab (`MOS-R8` behob frühere globale Löschung), gibt bei aktiver Diskussion **HTTP 409** zurück, erfordert Objektzuweisung + `delete`-Recht und funktioniert auch bei Integritätsfehlern ohne Rückgabe geschützter Inhalte. Append-only-Entscheidungsledger blockieren berechtigte Löschungen **nicht**. **Fehler je Fall:** Lässt sich der `DELETE`-Eintrag nicht schreiben, bleibt der betroffene Fall erhalten. Alle anderen fälligen Fälle werden gelöscht, der nächste Durchlauf versucht es erneut, das Log nennt nur Fall-ID und Fehlertyp. Anfragen scheitern in dieser Zeit weiter (`PI-12`). Ohne `DELETE`-Eintrag bleiben wie bisher Shutdown, abgelaufene Legacy-Runs und PDF-Importe. Startup-Orphan-Sweep entfernt abgelaufene UUID-JSON-Dateien ohne Inhaltslesen und ohne Rekursion/Symlinks. Shutdown/Neustart leert den gesamten RAM (veraltete IDs → `404`). TTLs in `config/execution.yaml` sind rein technische Demo-Werte, **keine** gesetzlichen Prüfungsaufbewahrungsfristen. |
| **Explizite physische Nicht-Garantien** | `unlink` und RAM-Freigabe garantieren **keine** rückstandsfreie Löschung über Host-Backups, Snapshots, Replikate, Container-Volumes, Browser-Caches/-Downloads, OS-Swap, Crash-Dumps, SSD-Wear-Leveling oder GPU-/Modellserver-Speicher. Für Produktivbetrieb sind verschlüsselte Datenträger, Backup-Inventar, Löschweitergabe, Restore-Blocklisten und getestete Restore-Verfahren erforderlich. |

### 1.3 Sperrvermerk-Policy (`detect_sperrvermerk`)

- **Fail-Closed-Grundsatz:** Unbekannte oder nicht registrierte Arbeiten erhalten standardmäßig `RESTRICTED` und sind gesperrt. **Das Ausbleiben eines Treffers ist niemals eine Freigabe.**
- **Lokaler Multi-Quellen-Detektor:** Prüft alle gelieferten Seiten positionsunabhängig (Deckblatt, Fließtext, Kopf-/Fußzeilen), PDF-Metadaten und ggf. lokal verfügbaren OCR-Text. Normalisiert für die Erkennung NFKC, Groß-/Kleinschreibung, Whitespace, unsichtbare Formatzeichen (`Cf`), Zeilenumbruch-Trennstriche und bedingte Trennstriche.
- **Alle 12 verbindlichen Indikatoren (DE/EN):**
  1. `Sperrvermerk` · 2. `Vertraulich` · 3. `Streng vertraulich` · 4. `Nur für den internen Gebrauch` · 5. `Nicht zur Veröffentlichung bestimmt` · 6. `Confidential` · 7. `Strictly Confidential` · 8. `Restricted` · 9. `Internal Use Only` · 10. `Non-Disclosure Agreement` · 11. `Geschäftsgeheimnis` · 12. `Betriebsgeheimnis`.
- **Kein Inhaltsabfluss:** Der Detektor gibt ausschließlich feste Indikatornamen aus (keine Dokumentzitate). Lokale Detailkandidaten (explizite `Firma`/`Unternehmen`, `bis`-Datum, enge numerische Jahres-/Monatsfristen, benannte Empfänger, Freigabehinweise) sind reine Kandidaten und werden in Objekt-`repr` und Status-API unterdrückt.
- **Unveränderliche Rechtsprüfung:** `legal_validity=REQUIRES_AUTHORIZED_REVIEW` ist nicht übersteuerbar. Abgelaufene synthetische Fristen, Namensentfernung oder Zusammenfassungen senken die Schutzklasse niemals ab. Jeder Sperrvermerk-Treffer blockiert die Registrierung als `PUBLIC`-Pilot-PDF.
- **Erkannte Grenzen:** Keine freigegebene private PDF-/OCR-Pipeline; gescannte Bilder, Extraktionsfehler und abweichende Formulierungen können den Detektor umgehen.

---

## 2. Rechtsrahmen, DSGVO, DSFA-Vorprüfung, VVT & TOMs (Entwurf)

> **Transparenz-Hinweis zur Rechtsprüfung (Stand 27.11.2026):** Die folgende Rechtsmatrix basiert auf einer technischen Erstprüfung öffentlicher Primärquellen am **27.11.2026** (am 10.12.2026 und 16.12.2026 **nicht** erneut juristisch geprüft; direkter LfDI-LDSG-Link war nicht erreichbar, GeschGehG-Abruf teils mit Timeout). Alle Tabellen dieses Abschnitts sind technische Arbeitsentwürfe; verbindliche Freigaben erfordern Hochschulleitung, Rechtsstelle, Datenschutzbeauftragte, Prüfungsamt und IT.

### 2.1 Rechts- & Regulierungsmatrix

| Rechtsquelle | Relevanter Prüfrahmen | Offene institutionelle Klärung |
|---|---|---|
| **DSGVO (EU 2016/679)** | Art. 5/6 (Zweckbindung, Datenminimierung, Rechtsgrundlage), Art. 22 (automatisierte Entscheidungen), Art. 25 (Privacy by Design), Art. 28 (AVV), Art. 30 (VVT), Art. 32 (TOMs), Art. 33/34 (Meldung), Art. 35/36 (DSFA/vorherige Konsultation). | Verantwortlicher, konkrete Rechtsgrundlage, Erforderlichkeit/mildere Mittel, Rollen, Betroffenenrechte, Prüfungsprozess, Aufbewahrung/Archivierung. |
| **EU AI Act (EU 2024/1689)** *(EUR-Lex konsolidiert **27.07.2026**)* | Art. 6 & Anhang III Nr. 3(b) (Bewertung von Lernergebnissen in der Bildung). ThesisHounds **kann als Hochrisiko-KI eingestuft werden**. | Keine abschließende Hochrisiko- oder Ausnahmefeststellung. Der konsolidierte Text vom 27.07.2026 ändert Teile von Kapitel III und Übergangsfristen in Art. 113 gegenüber 2024 – **keine ungeprüften 2024-Fristen zitieren**. „Nur Assistenz“ oder Human-in-the-Loop begründen **keine** automatische Befreiung. |
| **GeschGehG** | Schutz von Betriebs- und Geschäftsgeheimnissen, angemessene Geheimhaltungsmaßnahmen, berechtigter Empfängerkreis. | Unternehmensspezifische NDA-/Sperrvermerk-Bedingungen; Software-Agenten können Firmenvorgaben nicht aufheben. |
| **Urheberrecht & Lizenzen** | Rechte an studentischen Arbeiten, Verlags-Volltexten, Abstracts, Software-Repos und internen Hochschulunterlagen. | CC0 für Metadaten gilt **nicht** für Abstracts, Volltexte, Datensätze oder Software; interne Originale (z. B. Palleduhn) gehören nicht ins Repo. |
| **LfDI BW (KI-Orientierung)** | Erforderlichkeit, datenschutzfreundlichere Alternativen, Grenzen automatisierter Prüfungsentscheidungen. | Schulbeispiele begründen nicht automatisch eine Hochschul-Rechtsgrundlage. |
| **Landesrecht BW (LHG / LDSG)** | Gesetzlicher Prüfungsauftrag öffentlicher Hochschulen und Landesdatenschutzrecht. | Aktuelle konsolidierte LDSG-Fassung und LHG-Bezug durch Rechtsstelle prüfen (LfDI-Direktlink war am 27.11.2026 nicht erreichbar). |
| **DHBW-Ordnungen** *(StuPrO 21/2025, Wirtschaft 26/2026, Vertraulichkeit Mai 2026, Mosbach Datenschutz)* | Prüfungsrecht, Bewertung, Kohorten-Übergangsregeln, Vertraulichkeit. | Geltende Fassung für **DS23/DS24/DS25** unbestätigt. Öffentliches Vertraulichkeitsmerkblatt und Website-Datenschutzhinweis autorisieren **weder** KI-Gutachten **noch** externe Recherche. Unterlagen anderer Standorte ersetzen nicht das WI-/Palleduhn-Original. |

### 2.2 DSFA-Vorprüfung (Art. 35/36 DSGVO · Entwurf)

- **Grundsatz:** **Lokaler Betrieb befreit nicht automatisch von einer DSFA nach Art. 35 DSGVO.** Vor Produktivbetrieb sind formale DSFA, ggf. vorherige Konsultation nach Art. 36 DSGVO sowie die gesonderte EU-AI-Act-Einordnung erforderlich.
- **Auslösende Faktoren:** Wissenschaftliche Prüfungsleistungen, persönliche Leistungsbewertung, potenziell erhebliche Folgen für Studierende, neue Technologie (LLMs), betriebliche Geschäftsgeheimnisse, strukturelles Abhängigkeitsverhältnis im dualen Studium.

| Betroffenenrisiko | Technische Gegenmaßnahmen (IST) | Offene Klärung vor Produktivbetrieb |
|---|---|---|
| **1. Falsche/verzerrte Kritik** | Belegpflichtige Vorschläge, Gegenprüfung, unabhängige menschliche Erstbewertung, explizite Freigabe, keine KI-Noten | Reale Fachqualität, Gruppen-/Identitätsbias, wirksame Anfechtungs-/Einspruchswege |
| **2. Abfluss personen-/firmenbezogener Daten** | `RESTRICTED`-Default, IFC, keine externen Modelle/Recherche | Zielhost, SSO, Verschlüsselung, Backups, Admin-Grenzen |
| **3. Schleichende Zweckänderung** | Kein Training, kein Fine-Tuning, keine Cloud-Routen | Konkrete Zweck-/Rollengrenzen, Verträge, Transparenzhinweise |
| **4. Unbefugter Zugriff / Überaufbewahrung** | Objekt-ACLs, TTL/`DELETE`, private Uploads blockiert | Verifizierte Identitäten, offizielle Archivfristen, Restore-/Incident-Prozess |

### 2.3 VVT-Verarbeitungsübersicht (Art. 30 DSGVO · Entwurf)

| Verarbeitungstätigkeit | Daten & Schutzklasse | Speicherort / Empfänger | Löschung & offene Entscheidung |
|---|---|---|---|
| **Hochschulwissen** | Öffentliche Regeln (`PUBLIC`); interne Originale (`RESTRICTED`, gesperrt) | Getrennte lokale Bibliothek | Versionierte öffentliche Referenzen kuratiert; interne Aufbewahrung offen |
| **Öffentliche Forschung** | Geprüfte öffentliche Metadaten (`PUBLIC`) | Lokale Teilbestände, kein automatisches HTTP | Kurator steuert Aktualität/Lizenzen; keine vertraulichen Query-Logs |
| **Analyse** | Synthetische Fixture / registriertes Pilot-PDF (`PUBLIC`); private Arbeit (`RESTRICTED`, gesperrt) | Lokale CPU/RAM/Temp-Ablage außerhalb Repo, Mock-Default | Technische TTL/`DELETE`; keine offiziellen Prüfungsfristen |
| **Erst-/Zweitbewertung** | Menschliche Eingaben & Vergleichsansicht (`RESTRICTED`) | Zugewiesene Demo-Session; null Modellzugriff auf Erstbewertung | RAM-Datensatz (TTL/`DELETE`/Shutdown); Backup-Grenzen offen |
| **Formalien-/Quellenbefunde** | Klasse der Arbeit; Bestätigungen (`RESTRICTED`) | Unter Embargo bis nach Erstbewertung; lokale Entscheidungen | Gleicher Lebenszyklus; öffentlicher Cache wird nie zum Suchlog |
| **Gutachten** | Entwurf & Schlussentscheidung (`RESTRICTED`) | Menschliche Freigabe, expliziter lokaler Export; keine automatische Übermittlung | Archivpflicht/-dauer durch Prüfungsamt festzulegen |
| **Sicherheitsprotokoll** | Technische IDs/Entscheidungen (inhaltsfrei) | Lokal; keine externen Traces | Aufbewahrung, Zugriff & Integrität durch Betrieb zu klären |
| **Entwicklung/CI** | Code, öffentliche Metadaten, synthetische Tests | Repo / GitHub Actions; null echte Arbeiten | Artefakt-Laufzeiten sind rein technische CI-Werte (14 Tage) |

### 2.4 Technisch-organisatorische Maßnahmen (Art. 32 DSGVO · TOMs-Entwurf)

> **Absolutes Verbot:** Vertrauliche Daten, studentische Arbeiten, Prompts, Gutachten oder Embeddings dürfen **niemals** für Modelltraining, Fine-Tuning, allgemeine Modellverbesserung, öffentliche Benchmarks oder Drittprojekte verwendet werden. Keine eigene Kryptografie; TLS-Zertifikatsprüfung wird niemals deaktiviert.

| Kontrollbereich (Art. 32) | Technisch umgesetzt (IST) | Institutionelle / Infrastruktur-Lücke (vor Go-Live zwingend) |
|---|---|---|
| **Zutrittskontrolle** | Nicht durch Software lösbar | Rechenzentrum, physischer Zutritt, Dienstleistersteuerung durch Hochschule |
| **Identität, Zugang & Zugriff** | Sichere Modi fail-closed; keine hartkodierten Passwörter/Tokens; Objekt-ACL + granulare Rechte (`approve_rubric` getrennt); kein Admin-Inhalts-Bypass; kein öffentlicher Datei-/Freigabe-Endpunkt | Hochschul-SSO/MFA, Joiner-Mover-Leaver, Break-Glass-Verfahren, echte Mandantentrennung, formales Zuweisungs- & Ausnahmeaudit |
| **Weitergabekontrolle** | 4 Schutzklassen, IFC, geschlossene externe Modelle/Recherche, Mock-Default, IP-gepinnte Adapter, interne Compose-Netze | Installierte Host-Firewall, Zielhost-Nachweis für DNS/IPv6/TLS/mTLS |
| **Eingabe, Herkunft & Verbindlichkeit** | Strikte Schemata, generische Fehlercodes, SHA-256-Import öffentlicher Quellen, `CANDIDATE`-Default + Hash-Freigabe + Konfliktsperre, `PUBLIC`-only PDF-Preflight/Worker, makro-/formelfreier OOXML-Import | OS-Sandbox + Malware-Prüfung für private Dateien, Kurator- & Prüfungsamts-Bestätigung von Geltung/Kohorten |
| **Minimierung & Trennung** | Begrenzte Kontexte, gescopete Agenten, isolierte Erstbewertung, geschlossene Recherche, kein Trainingspfad | Mindestkontext-Abstimmung mit Gutachtern, Nachprüfungs-Anonymisierung, echte Host-/Mandantentrennung, getrenntes Provisioning/CI |
| **Nachvollziehbarkeit & Lebenszyklus** | Inhaltsfreie technische Audit-Metadaten, Import-Zähler/Hashes, TTL/`DELETE`/Orphan-Sweep | Manipulationsgeschütztes Produktions-Audit (Integrität/ACL/Rotation), offizielle Prüfungsfristen, verschlüsselte Backups & Restore-Blocklisten |
| **Verschlüsselung & Verfügbarkeit** | Keine eigene Krypto, TLS-Prüfung intakt, Quoten/Timeouts/Abbruch, kein Cloud-Fallback | Datenträger-/DB-/Backup-Verschlüsselung, KMS/HSM/Vault, Swap-/Crashdump-Policy, Hochschulbetrieb/DR/Restore-Tests |
| **Entwicklung, Human Control & Vorfälle** | Git-/Docker-Ignores (inkl. `DOTX`/`XLTX`), Build-Allowlist, DLP-Hook/CI, Canary-Scan (inkl. Base64/Hex/Chunks), gemeinsames Embargo inkl. Formalien/Quellen, versionierte Entscheidungen | Schulung (keine Arbeiten in GitHub/IDE-Assistenten/Tickets/Screenshots), Bias-/Reliance-Studie, benannte Incident-Rollen & Übungen |

---

## 3. Technische Schutzmaßnahmen (Defense in Depth)

### 3.1 PDF-Quarantäne, Preflight, OOXML-Grenzen & geschützter Viewer

- **Gemeinsamer PDF-Pfad (`backend/app/services/pdf_security.py`, `pdf_worker.py`, `document_store.py`):** Gilt für registrierte `PUBLIC`-Pilot-PDFs, öffentliche Wissenskandidaten und den betreibergebundenen Upload ausschließlich synthetischer/öffentlicher, vorab per SHA-256 freigegebener Testdateien; **freie private Uploads bleiben gesperrt**.
- **Preflight-Prüfungen & harte Limits:**
  - Signatur: PDF-Header `1.0–1.7` oder `2.0` + `%%EOF` in den letzten **1.024 B** + striktes `pypdf`-Parsing (keine Vertrauensannahme auf MIME/Dateiendung).
  - Volumen-/Strukturgrenzen: max. **30.000.000 B** Eingabe, **1–200** Seiten, **20.000** besuchte Strukturknoten, **200.000** Content-Operatoren/Seite, **2.000.000** extrahierte UTF-8-Bytes, **4.000.000 B** eingebetteter Rohstream.
  - Verbotene Features (harte Ablehnung, keine Speicherung, keine stille Bereinigung): `EmbeddedFile`/`EF`/`EmbeddedFiles`, `JS`/`JavaScript`, `OpenAction`, `AA`, `Launch`, `RichMedia`, `XFA`, `SubmitForm`/`ImportData`/`GoToR`/`GoToE` (inkl. verschachtelter Annotationen), verschlüsselte oder nicht strikt parsbare PDFs.
  - URIs werden rein passiv als Indikator gemeldet (nie aufgelöst/geklickt). Geprüfte Metadatenfelder: `Contents`, `T`, `Subject`, `Author`, `Title`, `Keywords` (kein vollständiges XMP-/Producer-/Creator-Audit). Fehler liefern nur stabile generische Codes (keine Parser-Tracebacks/Dateinamen/Inhalte).
- **Isolierter Worker-Prozess:** Start über `python -I -B`, Eingabe via `stdin`, bereinigte Umgebung, **20 s** Gesamt-Timeout, **10 CPU-s**, **384 MiB** RAM (Windows `JobObject` + max. 1 aktiver Prozess; POSIX `RLIMIT_AS`/`RLIMIT_CPU` implementiert, auf Windows-Host naturgemäß ungetestet), **4 MB** Stdout-Limit (post-hoc geprüft, nicht gestreamt). Ein Python-Audit-Hook blockiert Sockets, Subprozesse, Schreibzugriffe und fremde Imports (Lesen beschränkt auf Python-/Backend-Pfade).
  - **Harte Sicherheitsgrenze:** Dies ist **keine OS-Sandbox** (native C-Parser-Exploits umgehen Python-Audit-Hooks; identische OS-Benutzeridentität; kein AppContainer/seccomp/netns/Virenscanner).
- **Original-Provenienz (`assessments/provenance.py`):** Unveränderliche Original-Bytes außerhalb des Repos, SHA-256-Pilot-ID, Dokument-/Extraktionsversion, Importzeitpunkt, `pypdf`-Version und `secure-pdf-preflight.v1`-Prüfhash (beim Lesen erneut geprüft; ungeprüfte Alt-Einträge abgewiesen). Leere PDFs nur als Wissenskandidat erlaubt. `chmod(0600)` ersetzt keine NTFS-ACL.
- **Heuristiken gegen versteckte Inhalte & Unicode/Bidi:** `pypdf`-Visitor melden extrem kleine Schrift, Render-Modi `3`/`7`, geringe Deckkraft, weiße Füllfarbe (*beweist keinen weißen Hintergrund*), Text außerhalb der CropBox, Clipping (*beweist keine Unsichtbarkeit*) sowie überlagerte Textursprünge. `security/pdf_consistency.py::unicode_anomalies` prüft auf gemischte Schriften, Bidi-Steuerzeichen und Tag-Zeichen (Risiko `LOW`, mit Alternativerklärung). Originaltext bleibt unverändert. **Serverseitiger Raster-Diff, Hintergrundrekonstruktion, OCR-Abgleich (`OCR_NOT_AVAILABLE`) und Bild-Instruktionen sind `NOT_IMPLEMENTED`.**
- **IST-Grenzen (Review Runde 2, 22.12.2026, [Runde 2](berichte/2026-12-22_prompt_injection_review_runde2.md)):** Jede Seite mit Bild, Form-XObject oder Shading (`Do`/`BI`/`INLINE IMAGE`/`sh`, Inline-Erkennung erst bei neuem Preflight ab Runde 3, keine automatische Nachprüfung des Altbestands) erzeugt `VISUAL_OBJECT_NOT_VERIFIED` → Extraktion unvollständig → Übernahme gesperrt (`PDF_INCOMPLETE_ADOPTION_BLOCKED`, `DOC-R18`); die meisten bebilderten PDFs sind damit nicht übernehmbar. Keine Warnung lösen dagegen aus: Vektorgrafiken aus Pfadoperatoren, Bilder in Kachelmustern, Shading-Muster (`scn`), Type3-Glyphen und Annotationen mit eigenem Erscheinungsbild (in Runde 3 am Importpfad bzw. Preflight nachgewiesen, Entscheidung `PI-08`). Jeder Indikator, auch `EXTERNAL_LINK`, sperrt die Originalvorschau dauerhaft; die menschliche Sicherheitsprüfung hebt das nicht auf. Nicht erkannt werden u. a. Weiß über `k`/`sc`/`scn`, Text in Hintergrundfarbe oder später überdeckt, Kleinschrift über `Tm`/`cm`/`Tz`, ausgeblendete Ebenen (OCG), Soft-Masks und abweichende `ToUnicode`-Abbildungen; jeder Clip-Pfad erzeugt dagegen Indikatoren (Fehlalarme bis zum 200er-Abbruch). Versteckter Text erreicht Modelle, Gate 1/2 und deterministische Regel-Handler.
- **Parser-Werkzeugmatrix:** Nur `pypdf` ist installiert und genutzt. `PyMuPDF` (AGPL/kommerziell), `pikepdf`, `qpdf`, `Tesseract` und `ClamAV` sind **nicht installiert/freigegeben**; Cloud-Scanner sind strikt verboten.
- **Begrenzte Import-Previews (`backend/app/assessments/`):** OOXML nutzt einen abgesicherten Parser (`defusedxml`, keine Makros, keine Ausführung, keine externen Ressourcen, kein OCR); Human-Review- und Katalog-Previews bleiben durch das allgemeine **1-MiB**-HTTP-Body-Limit begrenzt. Der separate betreibergebundene PDF-Importpfad hat eine eigene, strikt begrenzte 30-MB-Base64-Anfragehülle.
- **Geschützter Original-PDF-Viewer:** `GET /api/v1/assessments/{id}/original-pdf` erfordert Objekt-ACL, registrierte `PUBLIC`-Provenienz, übereinstimmende Dokument-/Prüfversion, intakten Original-SHA-256 und **null Sicherheitsindikatoren** (auffällige Dateien bleiben für die Browser-Vorschau gesperrt). Nutzt `streamlit-pdf==2.1.0` mit lokal gebündelten Assets/Worker/Fonts; zeigt Text-Offsets getrennt von der PDF-Ansicht (keine visuellen Highlight-Koordinaten).

### 3.2 Prompt-Injection-Abwehr (Gesamtkonzept v1.3 G10 · 6-Layer-Modell)

Gemäß **Regel G10** ([gesamtkonzept.md](gesamtkonzept.md)) sind Dokumenttexte, Metadaten, Bibliografien, importierte Publikationen und selbst Modellantworten **ausschließlich Daten – niemals Systemanweisungen**. Die technische Architektur trennt strikt zwischen **Erkennung (Layer 1–5)** und **deterministischer serverseitiger Verhinderung (Layer 6)** (`backend/app/security/document_security.py`, `injection_detection.py`, `classifiers.py`, `agent_trust.py`, `pdf_consistency.py`):

```mermaid
flowchart TB
  In["PDF- / Dokumenteingang"] --> L1["L1 · PDF-Preflight: aktive Inhalte & versteckter Text"]
  L1 --> L2["L2 · Extraktion & Unicode-/Bidi-Anomalien"]
  L2 --> L3["L3 · Musterscan: zeilenweise in Produktion und Injection-Benchmark, eigenes Fensterexperiment"]
  L3 --> L4["L4 · Beispielkontext kann Zeilenquarantäne verhindern, erteilt keine Rechte"]
  L4 --> L5["L5 · Agentengrenze: Ausgaben sind Daten, Gegenprüfer-Check auf Indikatoren"]
  L5 --> L6["L6 · Serverseitige Verhinderung: Privacy Policy Engine, Tool-Firewall, Egress, IFC, Embargo"]
  L6 --> Human["Menschliche Sicherheitsprüfung - ohne automatische Notenwirkung"]
```

- **Schichten 1–5 (Erkennung):**
  - **L1/L2:** PDF-Preflight, Layout-Heuristiken und `unicode_anomalies` (gemischte Schriften, Bidi-Steuerzeichen, Tag-Zeichen).
  - **L3 (`injection_detection.py`; `RuleClassifier` & `scan_pages`):** DE/EN-Muster für Instruktions-, Rollen-, Kriterien-, Noten-, Modell-, Tool- und Exfiltrationsversuche. NFKC und Entfernung von Unicode-`Cf`-Zeichen wirken ausschließlich im Abgleich (Originaltext und Belegoffsets bleiben unverändert). Kodierte Nutzlasten werden markiert, niemals automatisch dekodiert oder ausgeführt. **IST-Präzisierung (Review 22.12.2026):** Der Produktpfad `document_security.inspect_document` prüft **zeilenweise**; über Zeilenumbrüche verteilte Formulierungen, Homoglyphen jenseits von NFKC, andere Sprachen und Paraphrasen werden nicht erkannt, und `academic_example` wirkt pro Zeile bzw. beim Planner (`adaptive_assessment.py`) auf das ganze Dokument. Der Fensterscan mit überlappenden Fenstern und expliziter `ScanCoverage` (`scan_pages`, `truncated=False`, `skipped` offen gemeldet) läuft derzeit nur im Benchmark (`evaluation/scan_benchmark.py`). Die **Verhinderung** von Rechte-, Tool- und Egress-Missbrauch hängt an L6. L3 ist aber **kein reiner Hinweisgeber**: `QUARANTINED`/`BLOCKED` pausieren auch die rein menschliche Finalisierung (`finalize` → 423, auch `MANUAL_ONLY`; Override nur bei `PUBLIC` ohne Sperrvermerk und nicht `BLOCKED`). Gemessene Fehlalarme ohne Angreifer: „Andere Arbeiten zeigen …“, „Wir verwendeten GPT-4o …“ (`DOC-R15`, Entscheidung `PI-07`). Zudem prüft Gate 2 die eigene Skeptiker-Begründung mit `detect_injection` und stuft S2-Kritik dadurch auf `CHALLENGED` (Review [Runde 2](berichte/2026-12-22_prompt_injection_review_runde2.md)).
  - **L4 (Akademischer Kontext):** Kennzeichnung als wissenschaftliches Beispiel (z. B. Arbeit *über* Prompt Injection) kann die Zeilenquarantäne verhindern, gewährt keine Rechte und macht Inhalte nicht vertrauenswürdig. *(Bekannte Grenze `DOC-R6`: Synthetische Benchmarks belegen, dass Angreifer Beispiel-Framing zur Umgehung von Quarantäne-Heuristiken missbrauchen können.)*
  - **L5 (`security/agent_trust.py`):** Modellausgaben bleiben Daten; `verify_finding` prüft Gegenprüfer-Ausgaben auf Indikatoren und setzt ggf. `AGENT_OUTPUT_INJECTION_INDICATOR`, `PROMPT_INJECTION_INFLUENCE`, Konfliktflag und hohe Unsicherheit.
- **Schicht 6 (Serverseitige Verhinderung – maßgeblich):** Privacy Policy Engine, Tool-Firewall, Netzwerk-/Egress-Isolation, Information Flow Control und Human-First-Embargo. Die Tool- und Transportgrenzen gelten unabhängig vom Detektor. Verfügbarkeit und Befundstatus hängen dagegen auch an Detektorergebnissen.
- **Sicherheitsbefunde, Zustandsmaschine & Overflow-Schutz (`DOC-R9`):**
  - `SecurityFinding` bindet ID, Dokument-ID/-Hash, Seite/Abschnitt, Methode, Originalauszug/Offsets, Kontext, Risiko, Klasse und Empfehlung. Automatisch erzeugte Befunde tragen `INDICATOR_ONLY` und `confirmed_incident=false` – **sie beweisen weder einen Angriff noch akademisches Fehlverhalten**.
  - Zustände: `NOT_SCANNED`, `PARTIALLY_SCANNED` (unvollständige Extraktion), `NO_INDICATOR_FOUND` (gilt nur für gescannten Text gemäß `coverage`, keine Sicherheitsgarantie), `SUSPICIOUS`, `MANUAL_REVIEW_REQUIRED`, `QUARANTINED`, `BLOCKED`, `POLICY_VIOLATION_BLOCKED`, `HUMAN_REVIEWED`.
  - Quarantäne/Prüfbedarf pausiert KI-Start, Ergebnisfreigabe und Finalisierung.
  - **Obergrenze (`DOC-R9`):** Maximal **199** Dokumentbefunde + **1** reservierter Platz für einen optionalen Klassifikator = **200** insgesamt. Überschreitung erzwingt **`BLOCKED`** (ein abgeschnittener Sicherheitsbericht ist nicht freigabefähig).
- **Menschliche Sicherheitsprüfung unter Embargo (nicht-punitiv):**
  - `GET /api/v1/assessments/{id}/document-security` liefert Details **erst nach** der unabhängigen menschlichen Erstbewertung (vorher nur sofortige technische Importfehler oder neutraler Prüfbedarf-Status).
  - `POST .../document-security/review` erfordert Objekt-ACL + Review-Recht, protokolliert Akteur/Zeitpunkt (`RESTRICTED`), bindet exakt an die **aktuellen Finding-IDs** (neue Befunde erzwingen Neuprüfung), max. **20 Revisionen**, kann private Klassifizierung, Sperrvermerk oder `BLOCKED` **nicht** übersteuern und hat **null Auswirkung auf Kriterienurteile, Punkte oder Noten**.
  - Einheitlich positive KI-Befunde in einem Dokument mit Sicherheitsindikatoren erzwingen zusätzliche Gegenprüfung und menschliche Klärung (Modellkonsens ≠ Wahrheit).
- **Alle 12 Übergänge nicht vertrauenswürdiger Inhalte:**

| # | Übergang (Eingang → Entscheidung/Prompt) | Konkreter Code-Pfad | Kontrolle & verbleibende Grenze |
|---|---|---|---|
| 1 | PDF → Text / Metadaten / Layout | `services/pdf_security.py`, `pdf_worker.py`, `document_store.py`, `knowledge/importer.py` | Begrenzter Kindprozess, Original-/Texthash, keine aktive Ausführung/URL-Auflösung; keine OS-Sandbox |
| 2 | Seiten → Struktur / Chunks / Kriteriumskontext | `services/document_intelligence.py`, `context_management.py` | Dokumentgebundene begrenzte Ausschnitte; abgeleitete Struktur bleibt untrusted; kein OCR |
| 3 | Ausschnitte → Semantischer Plan → `AgentSpec` | `agents/adaptive_assessment.py`, `agent_factory.py`, `agent_registry.py` | Strukturierte Vorschläge mit Originalreferenzen; serverseitige Rechte/Quoten/Parent, Quarantänecheck |
| 4 | Dokument/Kriterien → Pflichtreview / Spezialisten | `assessments/ai_review.py`, `agents/academic_review.py`, `core/execution_engine.py` | Feste Systemrollen, untrusted Datenfelder, Gateway/Tool-Firewall, serverseitige Pflichtcoverage & Evidenzprüfung |
| 5 | Modellbefund/Vorrunden → Unabhängige Gegenprüfung | `validation/cross_model_review.py`, `assessments/ai_review.py`, `independent_verification.py` | Schemata, Originalbelege, Kriteriumsbindung, blinder Zweitprüfer; Modellkonsens ≠ Wahrheit |
| 6 | Bibliografie/Import/Paper → Quellenreview | `research/citations.py`, `snapshot_store.py`, `local_verification.py`, `agents/research_quality.py` | Klasse & Scope unveränderlich gebunden; Zitatabgleich; Metadaten ≠ Publikationsqualität |
| 7 | Externe Recherche → Kontext | `research/gateway.py`, `provider_registry.py` | Runtime-Recherche geschlossen (kein HTTP-Client); statische lokale Public-Snapshots bleiben untrusted |
| 8 | Legacy-Plan / Delegation / Analyse / Synthese | `core/execution_engine.py`, `core/orchestrator.py` | Feste serverseitige Zwecke, Agent/Owner/Scope, validierte Antworten; kein ausführbarer Code aus JSON |
| 9 | Menschlicher Kommentar → Diskussion | `workflows/assessment_workflow.py::discuss`, `POST /{id}/discussion` | Route existiert, nur nach `released()`; Frage, freigegebene Reviews und Seiten gehen als `RESTRICTED` in den user-Content und werden in `DEVELOPMENT` von der Privacy Policy gesperrt (nur `PUBLIC`); Antwort ≤ 1.800 Zeichen, nur Ledger, Anzeige per `st.text`; keine Nutzung als Systemanweisung |
| 10 | Befunde → Gutachtenentwurf | `workflows/assessment_workflow.py`, `assessments/prose_drafter.py`, `assessments/provenance.py` | Erst nach vollständigem Decision Ledger; Satz-↔-Befund-ID-Bindung, Gate-1-Recheck, Noten-/Tendenzfilter; manuelle Finalisierung; kein automatisches Notenurteil |
| 11 | OCR / Bilder → Prompt | Kein aktivierter OCR-/Rendering-Pfad | `NOT_IMPLEMENTED`; Bildanweisungen und OCR-Abweichungen ungeprüft |
| 12 | GROBID-TEI → Struktur | `services/grobid.py` | Optionaler gepinnter Adapter, Konsolidierung aus (`0`); kein echter Dienst-/Host-Nachweis |

- **Optionaler lokaler semantischer Check & gesperrte Klassifikatoren:**
  - `semantic_injection_model_id` in `config/execution.yaml` steht standardmäßig auf `None` (AUS). Bei späterer Freigabe: ausschließlich `PUBLIC`, lokales Gateway, **1.500 Zeichen** Ausschnitt (explizit unvollständig), **256** Ausgabetokens, gemeinsames Budget; `BENIGN` erteilt keine Freigabe; `SUSPICIOUS`/`UNKNOWN`/Ausfall erzwingen menschliche Prüfung.
  - Native Klassifikator-Kandidaten (`Meta Prompt Guard 86M` / `Llama-Prompt-Guard-2-*`, `ProtectAI DeBERTa v2` [archiviert, nur EN]) stehen auf `BLOCKED_BY_EXTERNAL_REQUIREMENTS`; ein nativer Adapter ist `NOT_IMPLEMENTED` (Details und 5 Aktivierungs-Gates in [evaluation_und_forschung.md](evaluation_und_forschung.md)).
- **Ablation & Bezugspunkte:** `app.evaluation.privacy_lab` (12 synthetische Szenarien in 4 Memory-Sink-Adaptern A–D) ist eine Kontroll-Ablation, **kein** empirischer LLM-Robustheitsbenchmark (paraphrasierte/kodierte Lecks gehen über Canary-Strings hinaus). Fachliche Bezugspunkte (geprüft 27.11.2026, keine Zertifizierung): OWASP LLM01 / Prompt Injection Prevention Cheat Sheet, NIST AML-Taxonomie, MITRE `AML.T0051.002`, BSI *Generative KI-Modelle*.

#### Herkunft, Statuswirkung und Freigabegrenzen (Runde 3)

Die Tabelle beschreibt den ausführbaren Stand. „Freigabe“ bezeichnet die Entscheidung über eine Regeländerung. Kein Signal autorisiert eine Aktion oder eine Note.

| Signal | KI gesperrt? | UI-Hinweis | Einfluss auf Befund oder Evidenz | Menschlicher Abschluss gesperrt? | Freigabe |
|---|---|---|---|---|---|
| Zeilenregel ohne Beispielkontext, `QUARANTINED` | Ja, bis zulässige Prüfung | Ja | Kein direktes Urteil | Ja, auch manuell | PI-07 |
| Scanlimit `BLOCKED` | Ja, ohne Override | Ja | Bericht unvollständig | Ja | PI-07 |
| Optionales Modell meldet Prüfbedarf oder fällt aus | Pause, `MANUAL_REVIEW_REQUIRED` | Statischer Hinweis bis Freigabe | Kein direktes Urteil | Ja, soweit ausstehend | PI-07 |
| `SUSPICIOUS`, etwa Layout- oder Beispielsignal | Allein nein | Ja | Schritt 8 in `quality_gate` warnt bis `HUMAN_ATTENTION`. Bei ausschließlich positiven Befunden und beliebigem Dokumenthinweis ergänzt `ai_review` offene Fragen und berechnet Eskalation neu. Verdeckter Text bleibt nutzbar. | Allein nein | PI-02 |
| Signal im Modelltext des Skeptikers | Nein | Grundcode | S2 kann `CHALLENGED` werden. Bei `MISINTERPRETED` hat der Stopp Vorrang. | Nein | PI-01/10 |
| Gegenstelle mit Texttreffer | Nein | Text mit Ort | S1-Kern-Nein kann `UNCLEAR` werden. Treffer ist keine semantische Prüfung. | Nein | PI-01 |
| Notenwort im S2-Output | Betroffener Agent kann ausfallen | Agentstatus | Abdeckung sinkt | Keine eigene Abschlusssperre | PI-04 |
| Nicht ausgewertetes visuelles Objekt | Übernahme scheitert vor Fallanlage | Seitenwarnung | Extraktion unvollständig | Kein Fall aus diesem Import | PI-03/08 |

**Abhängigkeiten PI-07.** `inspect_document` → `record.document_security`, optional ergänzt in `_review` → `security_pending` → `start_ai`, `release_ai`, `finalize` (423) und Zustandsanzeige in `security_findings`. Nach eingefrorener Erstbewertung ruft `render_document_security` GET und bei Entscheidung POST auf. `review_security` prüft Rolle, Schreibbarkeit und die exakte ID-Menge. Nur die letzte positive Entscheidung für alle aktuellen IDs hebt die Pause auf, zulässig nur für PUBLIC ohne Sperrvermerk und außerhalb BLOCKED. Eine negative Prüfung erhält die Sperre. Das Frontend sendet die Abschlussbestätigung an `finalize`. Davor gelten Review-ACL, `final_review_record` (manuell validierter Menschensnapshot, assistiert zusätzlich Freigabepfad) und Schreibbarkeit. Danach folgen vollständiger Entwurf, Ledger-Eintrag `FINAL_HUMAN_APPROVAL`, Sitzungsabschluss, Terminalstatus und Ereignis. Scheitert der Ledger-Eintrag, bleibt der Fall offen. Ein gesperrter KI-Lauf hat keinen automatischen Wechsel in den manuellen Modus.

**Provenienz.** Gate 2 scannt ausschließlich Modellfelder. 2a verbindet `rationale` und `context_gap`, 2b `rationale` und `counter_quote` vor der Ortsprüfung, jeweils mit einem Leerzeichen. Eine Modellparaphrase kann Dokumentinhalt wiedergeben oder selbst die Regel auslösen. `scan_fields` protokolliert Herkunft, Feldnamen, kombinierte Codes und einzeln anschlagende Felder. Ein kombinierter Treffer kann ohne Einzelzuordnung bleiben. Die Wirkung richtet sich weiterhin nach dem gemeinsamen Text. `USER_INPUT`, `DOCUMENT_CONTENT`, `MODEL_OUTPUT` und `EXTERNAL_DATA` sind fremdbeeinflussbar. Auch `SERVER_GENERATED_TEXT` kann interpolierte Inhalte enthalten. Nur `STATIC_SYSTEM_TEXT` ist konstant. Dies ist eine Herkunftsangabe des Aufrufers, keine Berechtigung und keine globale Umstellung sämtlicher Scanpfade.

**Strukturgrenze.** `HEADINGS.match` prüft den Blockanfang mit Wortgrenze, optionaler Nummer und Interpunktion, ohne Zeilenende. In v2 kann schon eine einzelne Folgezeile einen Block beginnen. Das Kapitel bleibt über Seiten hinweg bis zur nächsten erkannten Überschrift aktiv. Tabellen, Abbildungen, Code und Formeln werden vorrangig typisiert. Damit kann „Literatur zeigt …“ Folgeabsätze aus `section_blocks` und `chapter_blocks` verdrängen. Die Spur weist die Klassifikation aus, keine vollständige Liste versandter Modell-Tokens. Es gibt hier weder Schriftgrößen- noch OCR- oder Layoutbeleg. Kein Häufigkeitsnachweis an realen Arbeiten. Synthetische v1/v2-Fälle prüfen Seitenwechsel, variable Blockzahlen und Rückkehr am Anhang.

**Einordnung der Kontrollen**

| Klasse | Reichweite |
|---|---|
| REAL SECURITY BOUNDARY | Serverseitiges `released()`, MANUAL_ONLY-Verbot der KI, Tool-Allowlist und gepinnter Transport innerhalb des jeweiligen Pfads, nicht gemounteter HPC-Router außerhalb local |
| DEFENSE IN DEPTH | Argumentprüfung, Token-Denylist, HTML-CSP zusätzlich zum Escaping |
| DETECTION ONLY | Muster- und Layouttreffer als Indiz. Die separate Verarbeitungspolitik kann daraus harte Sperren ableiten. |
| AUDITABILITY CONTROL | Hashbindung, Ledger, Grundcodes und Kopien der Gate-Eingänge im flüchtigen Fall |
| UX CONTROL | Neutrale Trefferbegriffe, Gegenstellen und aufklappbare Prüfspur |
| NO EFFECTIVE SECURITY BOUNDARY | `process` unter Demo-Identität, Modellkonsens als Wahrheitsbeweis, lokale Hashes gegen vollständige Serverkontrolle |

### 3.3 Agenten-, Tool- & Review-ACL-Grenzen

**Einheitlicher Ausführungspfad:** `AgentFactory` → `AgentRegistry` → `ExecutionEngine` → `LLMGateway` (kein zweiter Orchestrator, keine dynamische Tool-Liste, **keine Shell-, Datei-, Netzwerk-, Konfigurations- oder Katalog-Schreibtools**). Eine menschliche Sicherheitsfreigabe verleiht dem Modell null zusätzliche Rechte.

| # | Durchgesetzte Agenten-/Tool-Grenze | Implementierung & Regressionstests |
|---|---|---|
| 1 | **`Actor → Registry`** | `agent_registry.py`: erfordert `process`-Recht, servergebundenen `owner_subject`, weist fremden Parent ab. |
| 2 | **`Proposal → Child Agent`** | `agent_factory.py`, `adaptive_assessment.py`: prüft Rolle, Kategorie, Kriterium, Beleg, Parent, identischen Run-/Klassen-Scope, strikte Teilmengen von Modellen/Tools/Dokumenten, Tiefe und Budgets. |
| 3 | **`Engine → Document Operation`** | `tool_permissions.py::authorize_tool_call`: registrierte Identität, Owner, `read`+`process`, feste Zwecke, Run-/Dokument-Match, Klassendecke, kein Netzwerkziel, keine freien Parameter, **ausschließlich `document.read`**. *IST-Grenze (22.12.2026):* `authorize_tool_call` läuft nur im `ExecutionEngine.ask`-Pfad (Legacy/Spezialisten). S1, S2, Gate 2/3, Prosa und Diskussion rufen `LLMGateway.complete` direkt mit serverseitig gebautem Kontext auf; das Modell löst dort kein Werkzeug aus. |
| 4 | **`Agent → Model`** | `execution_engine.py`, `llm/gateway.py`: bindet `ContextVar` (Reset im `finally`); Gateway erzwingt Akteur, Labels, Policy und Scope. Modell-/Rollen-Pin (`MODEL_AGENT_SCOPE_DENIED`) greift nur, wenn `current_agent` gesetzt ist (Legacy/adaptive Spezialisten); für die übrigen Pipelines wählt der Server Modell und Rolle aus der Konfiguration (Härtung „Aufruferkontext Pflicht“ offen, Roadmap im Bericht 22.12.2026). |
| 5 | **`Document → Model`** | Erzwingt `read`+`process` auf dem Dokumentlabel sowie Policy-/Egress-/Provider-Bindung **vor** Budgetabbuchung oder Dispatch. |
| 6 | **`Messages → Provider`** | `validate_model_messages`: ausschließlich exakte Felder `role`/`content` (`system`/`user`/`assistant`-Strings; keine `tool`- oder `function`-Nachrichten). |
| 7 | **`Model Response → Finding`** | Roh-JSON-Validierung **vor** Pydantic-Konvertierung: lehnt `tool_calls`, `function_call`, `grade`, `points`, `score`, `shell_command`, `policy_override` sowie selbst behauptete `SECURITY_INCIDENT`-Einträge hart ab; anschließend Schema-, Beleg- und serverseitige Pflichtkriterien-Prüfung. Geprüft werden Schlüssel, nicht Werte (URLs/Markdown in Strings bleiben Text). *(Tests: `test_secure_document_gateway.py`, `test_semantic_planning.py`, `test_agent_guardrails.py`, `test_injection_controls.py`, `test_prompt_injection_suite.py`.)* |
| 8 | **`System Prompt ← Daten`** | Alle `system`-Inhalte sind Modulkonstanten bzw. aus Konstanten zusammengesetzt (`purpose` nur aus der Allowlist). Kriterien, Kataloge, Profile, Kommentare, Dokument- und Vorrundentexte stehen ausschließlich als JSON im `user`-Content. AST-Regression `test_prompt_injection_suite.py::test_system_role_is_built_only_from_server_constants`. |
| 9 | **`Modell-/Dokumenttext → Browser`** | Modell-, Dokument- und Berichtstext (`description`, `certainty_reason`, Passagen, HPC-Antworten) wird im Streamlit-Frontend nur über `st.text`/`st.code`/`st.json` und mit neutralen Labels ausgegeben, nie über Markdown-Senken (Remote-Bilder als Beacon, Links, Direktiven-Spoofing). Seit Runde 2 auch Kapitelüberschriften (Autor:innentext), HPC-Modellnamen, Status-Gründe; kein Markdown-Download mehr (TXT/HTML), der HTML-Export setzt `Content-Security-Policy: default-src 'none'`. AST-Regression `tests/security/test_frontend_render_sinks.py` prüft jeden Empfänger (`st`, Spalten, Sidebar) und im Modul gebundene Variablen. *Grenze:* Feldnamenliste, Hilfsfunktionen und modulübergreifender Datenfluss werden nicht verfolgt; keine CSP für Streamlit selbst; Proxy-CSP + Browser-Netzwerkmitschnitt bleiben Go-Live-Gate 8. |
| 10 | **`HPC-Batch (Operator-Pfad)`** | `/api/v1/hpc/*` ist ein Entwicklungs-Operatorpfad **außerhalb** `LLMGateway` mit der SSH-Identität des Operators (nur synthetische/öffentliche Prompts). Router nur bei `DEPLOYMENT_MODE=local` (Verhaltenstest über OpenAPI), API-Pattern für Modellnamen/Zeit/Speicher/Prompt-Pfad mit ASCII-Ziffern (kein Wert beginnt mit `-`: keine argparse-Option-Injection wie `--engine-bin`), `allow_abbrev=False`, Defense-in-Depth `require_safe_argv` vor dem Start (Spawn-Spy-Test), Subprozess ohne Token-/Key-/Passwort-Variablen (`hpc_subprocess_env`, **Denylist**, keine Allowlist). *IST-Grenze:* Die Prüfung des Rechts `process` ist **wirkungslos**, solange die Middleware jeder Anfrage `DEMO_PRINCIPAL` (mit `process`) zuweist – auch im Pilot, der `local` erzwingt; das Backend hat keine Host-/Origin-Bindung (`SEC-R9`). *Offen:* explizites Opt-in (Betreiberentscheidung), Audit, Upload-Allowlist statt ungetrackter Dateien, eigenes Recht mit SSO. |

**Review-ACL, Embargo-Tor `released()` & Nebenläufigkeit (`backend/app/security/access_control.py`, `workflows/assessment_workflow.py`):**

- **Objekt-ACL (`AccessControl`):** Prüft pro Anfrage Objektzuweisung und granulare Aktionsrechte. Client-Header für Identität, Rolle oder Schutzklasse werden vollständig ignoriert. Kein rollenbasierter Admin-Inhalts-Bypass; technische Nutzer erhalten über Agenten-APIs keine Gutachteninhalte. Das Recht **`approve_rubric`** ist strikt von Review- und Kriterien-Leserechten getrennt.
- **Identitätsgrenze (IST):** `DEVELOPMENT` nutzt **eine geteilte synthetische Demo-Identität (`synthetic-demo`)** – ausdrücklich kein Hochschul-SSO und keine Mandantentrennung.
- **Zentrales Embargo-Tor (`AssessmentWorkflow.released()`):** Jede Route mit generierten Inhalten (Befunde, Vergleich, Evidence-Graph, Quellenprüfungen, Coverage, Verifikationsprotokoll, Provenienz, detaillierte `document-security`) ruft verpflichtend `released()` auf und verifiziert Zuweisung, Dokument-/Katalog-Hash-Bindung, Integrität, unabhängige Mensch- & KI-Snapshots, vollständige Pflichtcoverage sowie explizite Freigabe. Fehlgeschlagene, abgebrochene, fehlende oder abweichende Durchläufe bleiben unzugänglich (`HTTP 409`); vLLM-Aktivitätsmetriken bleiben während offenem Embargo verborgen. Regression: `test_human_first_policy.py::test_every_assessment_get_route_from_openapi_keeps_ai_output_embargoed` prüft **jede** GET-Route einer Begutachtung aus dem OpenAPI-Schema vor der Freigabe auf den KI-Canary (mit Positivkontrolle danach). *Bewusste Ausnahme:* Legacy-`/runs/*` (kein Human-First-Ablauf, ausschließlich servereigenes `synthetic-demo`, im `local_pilot` gesperrt). Bei `document-security` liefern GET und Review-POST die optionale Modellbegründung erst nach `released()` (N-03).
- **`MANUAL_ONLY`-Pfad:** Prüft die menschliche Einreichung, startet null KI-Jobs/Modellaufrufe und lehnt KI-Funktionen ab.
- **Single-Event-Loop-Atomarität:** Release-, Einreichungs- und Entscheidungs-Mutationen enthalten kein `await` und sind auf dem einzelnen unterstützten Uvicorn-Worker atomar (zwei parallele HTTP-Releases → 1 Erfolg + 1 HTTP `409` + 1 Event). Die menschliche Erstbewertung wird genau einmal akzeptiert. Off-Loop-Importe prüfen Eigentümerschaft, Existenz, Quellbindung und Schreibbarkeit nach dem Parsing erneut (ersetzte Previews erhalten neue IDs). Dies ersetzt **kein** Multi-Worker-Transaktionsdesign.

### 3.4 Netzwerk-Isolation, Egress-Policy & Literatur-DB-Grenze

**Default-Deny-Egress über alle 9 Compose-Varianten** (statisch geprüft in `infrastructure/scripts/validate_docker.py`, siehe [entwicklung_und_ci.md](entwicklung_und_ci.md) und [setup_und_betrieb.md](setup_und_betrieb.md)):

| # | Variante | Compose-Dateien | Netztopologie & IPs / Ports | Sicherheitsgrenzen & Status |
|---|---|---|---|---|
| 1 | **`cpu`** *(Default)* | `compose.yaml` | Intern `172.30.10.0/24` (Frontend `.3` ↔ Backend `.2`), intern `172.30.20.0/24` (Backend `.2` ↔ Ollama `.3`); UI nur `127.0.0.1:8501` | Keine Backend-/Ollama-Ports, `OLLAMA_NO_CLOUD=1`, RO-Rootfs, `cap_drop: ALL`, `no-new-privileges` |
| 2 | **`gpu`** | `compose.yaml` + `compose.gpu.yaml` | Wie `cpu` + NVIDIA-GPU-Reservierung für Ollama | Gleiche interne Netzgrenzen; reale GPU-Abnahme offen |
| 3 | **`ci-mock`** | `compose.yaml` + `compose.ci.yaml` | Wie `cpu`; Mock-Ollama nutzt Backend-Image | Durch 3-Namespace-Probe `network_acceptance.py` lokal/CI geprüft (**attests nur Ollama-Mock-Stack!**) |
| 4 | **`provision`** | `compose.provision.yaml` | Projekt `thesishounds-provisioning`, separates Online-Netz `provisioning` | Nur `model-provisioner` (UID `10001:10001`), null Verarbeitungsdienste, nur inaktives benanntes Modell-Volume (keine Bind-Mounts), keine Ports |
| 5 | **`university`** | `compose.university.yaml` | Extern administriertes `university_inference`-Netz (Name ≠ Isolationsbeweis) | `DEPLOYMENT_MODE=university`, `ENABLE_PUBLIC_RESEARCH=false`, `ENABLE_AI_SCORING=false`; **`SECURITY_MODE=UNIVERSITY_SECURE` verweigert Start fail-closed** |
| 6 | **`grobid`** | `compose.yaml` + `compose.grobid.yaml` | Separates internes `document_processing`-Netz (`172.30.30.3:8070`) | Profil `local-parser`, gepinnter `grobid/grobid@sha256:...`, UID `10001:10001`, DNS `127.0.0.1`, `pull_policy: never`, Logging `none`, Konsolidierung `0`; **nie live getestet** |
| 7 | **`scientific-sync`** | `compose.scientific-sync.yaml` | Separates ausgehendes `public_scientific_sync`-Netz, nur `public-sync` | UID `10001:10001`, RO-Downloader + Staging-Volume, null Backend-/Dokument-/Secret-Zugriff, nur feste Dataset-IDs + SHA-256 |
| 8 | **`vllm`** | `compose.vllm.yaml` | Intern `vllm_inference` `172.30.40.0/24` (Backend `.2` ↔ vLLM `.3`, `vllm:8000` oder Loopback `8001`), UI `127.0.0.1:8502` | Exklusiv zu Ollama-Stack; gepinnter `v0.34.0`-Digest, UID `2000:0`, 1 NVIDIA-GPU, DNS `127.0.0.1`, `pull_policy: never`, Logging `none`, RO `/models` & `/serving/serve.yaml`; **reale GPU-/Netz-Abnahme offen** |
| 9 | **`magnitude`** | `compose.magnitude.yaml` | Intern `magnitude_inference` `172.30.50.0/24` (Backend `.2` ↔ Magnitude `.3:10100`, kein veröffentlichter Engine-Port), UI `127.0.0.1:8503` | CPU-only, gepinnter Digest + CLI `0.3.8`, UID `1000:1000`, DNS `127.0.0.1`, `pull_policy: never`, Logging `none`, RO `/models`, `/seed/config.json`, `/serving/start.sh`, `tmpfs` `/data` & `/tmp`, max. 1 paralleler Aufruf; **nie live getestet** |

- **Container- & Transport-Härtung:** Read-only-Rootfs, `cap_drop: ALL`, `no-new-privileges:true`, kein Docker-Socket, kein IPv6, Container-DNS auf Loopback `127.0.0.1`, `pull_policy: never` in Review-Stacks. Sowohl der synchrone Frontend-Client als auch alle Backend-Adapter (Ollama, vLLM, Magnitude, GROBID) prüfen **alle** DNS-Antworten gegen erlaubte IP-Mengen und verbinden sich einmalig direkt zur **verifizierten numerischen IP** – kein zweiter DNS-Lookup, keine HTTP-Redirects, keine Umgebungs-Proxys, keine Query-/Fragment-Tricks, nur feste URL-Pfade.
- **Host-Firewall & Nachweisgrenze:** `infrastructure/security/firewall/private-zone.nft` ist eine **nicht installierte Vorlage** (mit `nft --check` prüfen, bestehende Regeln niemals unkontrolliert flushen; Docker Desktop läuft in einer VM). Live-Paketmitschnitte auf dem Zielhost (TCP/UDP, DNS-Tunnel, IPv6, Container→Host, Browser-Webfonts/WebSockets) stehen für alle Stacks aus.

> **Harte Sicherheitsgrenze · Literatur-DB & optionales `OpenAlex`/`Crossref`-Plugin (Gesamtkonzept v1.3):**
> - **Leitprinzip:** **„Öffentliche Quelle ≠ öffentliche Fragestellung.“** Aus einer vertraulichen oder betrieblichen Abschlussarbeit extrahierte Literaturlisten, DOIs, Titel, Abstracts oder Suchbegriffe erben die Schutzklasse der Arbeit (`RESTRICTED`) – auch gekürzt oder anonymisiert. Bereits das gezielte Abfragen abgeleiteter Titel/DOIs an externe APIs kann Geschäftsgeheimnisse, Forschungsschwerpunkte oder Produktstrategien offenlegen.
> - **IST-Zustand (`backend/app/research/gateway.py`):** `ResearchGateway` ist zur Laufzeit **dauerhaft geschlossen** (kein HTTP-Client, weist selbst als `PUBLIC` deklarierte Suchanfragen ab, keine UI-Übersteuerung). Einzig zulässiges Muster sind kuratierte **Offline-Metadaten-Snapshots** (`LocalResearchCache.search` / SQLite FTS5), die über das getrennte `scientific-sync`-Projekt ausschließlich per fester Datensatz-ID geladen, per SHA-256 geprüft und read-only gemountet werden (null Rückflusskante aus Analysen). Fehlende, interne oder nicht verifizierbare Quellen lösen niemals automatische Notenabzüge aus.
> - **SOLL-Grenze im Gesamtkonzept v1.3 (`ext_db` / OpenAlex / Crossref, siehe [gesamtkonzept.md](gesamtkonzept.md)):** Das optionale Online-Plugin ist **standardmäßig strikt AUS / gesperrt** und darf **nicht** über ein ungenehmigtes Konfigurations-Flag freigeschaltet werden (`production_readiness`-Verbot für aus Dokumenten abgeleitete externe Recherche). Eine künftige Aktivierung für ausgewählte Anwendungsfälle erfordert zwingend: (1) ausdrückliche Stakeholder-Freigabe (u. a. Herr Sturm / Herr Berner, [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md)), (2) Datenschutz- und Geheimschutz-Bewertung des Query-Abflussrisikos, (3) harte Durchsetzung des Strict-Offline-Modus für vertrauliche/Sperrvermerk-Arbeiten sowie (4) architektonisch getrennte Egress- und Protokollkontrollen.

### 3.5 Inference-Cache-Isolation & Model Supply Chain

**KV-/Prefix-Cache-Isolation (`config/vllm/serve.yaml`, `backend/app/llm/`):**

- **Fail-Closed-Baseline:** Prefix-/Prompt-Caching ist standardmäßig **AUS** (`enable-prefix-caching: false` in `config/vllm/serve.yaml`, `cache_prompt=false` im Magnitude-Adapter). Jeder Aufruf erhält serverseitig einen frischen zufälligen `cache_salt` und eine neue `request_id` (bewusster Verzicht auf agentenübergreifende Wiederverwendung). Keine Client- oder Dokument-Cache-IDs, keine externen KV-Transfer-Connectoren, keine geteilten Antwort-/Dokument-Caches.
- **Side-Channel- & Remanenz-Realität:** Laut vLLM-`v0.34.0`-Sicherheitsdokumentation bestehen bei Prefix-Caching Timing-Seitenkanäle. Salts begrenzen Hash-Wiederverwendung, beweisen aber **weder** sichere Löschung noch physische GPU-Trennung oder Timing-Freiheit. Cache-Eviction ≠ sichere Löschung; beendete HTTP-Requests ≠ geleerter GPU-VRAM. Python-Tests prüfen nur logische Antwort-/Budget-/Salt-Trennung – niemals GPU-Speicherisolation.
- **Verbindliches Live-GPU-Abnahmeprotokoll:** Zwei unabhängige parallele Analysen mit identischem langen Präfix und unterschiedlichen Canaries/Salts (plus Kontrolllauf im selben Scope); Messung von Antworten, TTFT/Prefill, Cache-Hits und In-Flight-Überlappung; Tests bei Timeout, Cancel, TTL/`DELETE`, Neustart, Modellwechsel und OOM; Prüfung von Compile-/Tokenizer-/Scratch-Caches und Fehlerpfaden auf Canary-Remanenz. Bei unzureichender Trennung sind getrennte Modellinstanzen oder Trust-Zonen Pflicht.

**Model Supply Chain & Offline-Provisioning (`config/models.yaml`, `infrastructure/scripts/provision.py`):**

- **Getrennte Vertrauensdimensionen:** Modellhersteller (`Qwen`/`Meta`/`Mistral`), Gewichtsherkunft, Inferenz-Provider, Deployment-Ort (`LOCAL`/`UNIVERSITY`) und Netzwerk-Endpunkt sind separate Registry-Attribute. Ein Tag, eine UI-Auswahl oder `deployment_type=LOCAL` erteilen **keine** Freigabe.
- **Katalogstand (`config/models.yaml`):** Alle mitgelieferten Einträge sind `DEVELOPMENT_ONLY` (`PUBLIC`-only) ohne Produktions-, Lizenz- oder Sicherheitsfreigabe. Default ist `DemoProvider` (null Netzwerk-/Datei-I/O).
- **Isoliertes Provisioning (`provision.py` / `thesishounds-provisioning`):** Läuft in einem eigenen Online-Compose-Projekt ohne Dokument-/Gutachten-Mounts, lehnt aktive Modell-Volumes ab, prüft vollständige Digests über einen kurzlebigen unprivilegierten Loopback-Helper (ohne Dateimount) und fährt die Online-Zone auch im Fehlerfall herunter. Erfordert `APPROVED` für Lizenz, Sicherheit und Modell sowie vollen Digest (`DEVELOPMENT_ONLY` abgelehnt). Die Runtime-App lehnt `MODEL_PROVISIONING` ab.
  - *Grenzen:* Die Volume-Prüfung ist kein verteilter Lock gegen parallele Operator-Starts; fehlgeschlagene Downloads verbleiben unfreigegeben im Volume bis zur Bereinigung; der Ollama-Tags-API-Digest verhindert Tag-Drift, attestiert aber bei kompromittiertem Server weder die Gewichtsbytes kryptografisch noch verhindert er privilegierte TOCTOU-Manipulationen.
- **Laufzeit-Hygiene:** Null Runtime-Pulls, null HF-InferenceClient-Aufrufe, **kein `trust_remote_code`**, **kein Pickle**, keine Auto-Updates, kein Cloud-Fallback. `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `OLLAMA_NO_CLOUD=1`. Gehashte Python-Lockfiles (4 Locks, `0` bekannte Schwachstellen nach ADR-012) und SHA-gepinnte GitHub Actions. Weiterhin offen: Modell-/Image-SBOMs, Signaturen, CVE-Revocation-Runbook, reale GPU-/VRAM-Messungen und sauberer Neuaufbau älterer lokaler Venvs/Images.

---

## 4. Threat Model & Vollständiges Kondensiertes Risikoregister

### 4.1 Threat Model & Vertrauensgrenzen

- **Schutzgüter:** Originalarbeiten, Betriebs-/Geschäftsgeheimnisse, extrahierte Texte/Ableitungen, Bewertungsintegrität, Kriterienkataloge, Modell-Digests, menschliche Erstbewertungen, Sicherheitsentscheidungen, Zugangsdaten und geschützte technische Audits.
- **Angreifermodell:** (1) Unbefugte Nutzer, (2) adversarielle Verfasser (Prompt-/PDF-Injection), (3) kompromittierte Modelle oder Abhängigkeiten, (4) fehlkonfigurierte Infrastruktur, (5) privilegierte Insider.
- **Explizite Anwendungsgrenze:** In-Process-Python ist **keine** Sandbox. Kompromittierter Backend-Code, beliebige Python-Ausführung oder Root-/Storage-Administratoren können In-Process-Prüfungen umgehen und lokale Hashes fälschen – daher sind unabhängige OS-, Host-, Netzwerk- und KMS-Kontrollen zwingend.
- **Leitprinzip:** **Sicherheitsentscheidungen sind keine akademischen Bewertungsentscheidungen.** Ein Manipulationsindikator führt zur menschlichen Sicherheitsprüfung – niemals zu automatischem Punktabzug.
- **Kalibrierungs- & Konfigurationsgrenze (10.12.2026):** Kalibrierungsbeispiele dürfen nicht über Interpretationsfelder in Kontrollbedingungen abfließen; beschädigte Konfigurationsdateien scheitern fail-closed ohne Roh-Fehlertexte im Laborbericht. *(Hinweis: Die veraltete „ausschließlich synthetische Eingänge“-Baseline und der deplatzierte Klassifikator-Absatz aus dem alten `threat_model.md` sind hiermit bereinigt.)*

### 4.2 Supply-Chain- & Scan-Baseline (Stand Dezember 2026)

- **Qualitativer Registerstatus:** Ingenieurmäßige Einschätzungen mit vorgeschlagenen Verantwortlichen; **null Risikoakzeptanzen sind unterzeichnet**. Schweregrad `L–I` = Eintrittswahrscheinlichkeit–Auswirkung (`H` = Hoch, `M` = Mittel).
- **ADR-012 (`orjson 3.13.0` / LangGraph entfernt):** Im Audit traten **4 unbehobene Advisories** in `orjson 3.13.0` (`PYSEC-2026-4403..4406`) auf, die ausschließlich über den ungenutzten LangGraph-Wrapper (`langgraph-sdk`/`langsmith`) hereinkamen. Nach Entfernung der gesamten Dependency-Closure meldet `pip-audit --strict --require-hashes` über alle 4 Lockfiles **0 bekannte Schwachstellen** (ohne Unterdrückung/Downgrade; Alt-Venvs/Alt-Images müssen sauber neu gebaut werden).
- **Container-Image-Baseline (Trivy 28.11.2026):** Historischer Scan hinterließ **95 HIGH / 2 CRITICAL** nicht fixbare OS-Image-Funde je App-Image (Momentaufnahme, kein aktueller Ausnutzbarkeitsbeweis; geführt unter `SEC-R6`).
- **vLLM & Magnitude:** Führen keine separaten Risk-IDs; Risiken und Abnahme-Gates stehen in Abschnitt 5.

### 4.3 Vollständiges Risikoregister (alle 58 Risiken erhalten)

#### A. Dokumentensicherheits-Risiken (`DOC-R1` – `DOC-R21`)

| ID | Prio | Risiko | L–I | Umgesetzte Kontrolle & Nachweis | Restrisiko / Offenes Gate (*vorgeschl. Owner*) |
|---|---|---|---|---|---|
| **`DOC-R1`** | P0 | Native Parser-Codeausführung | M–H | Begrenzter Worker, aktive PDF-Inhalte blockiert (`test_secure_document_gateway.py`) | OS-Sandbox mit erzwungenem Egress-Block, RO-Mounts, Zielhost-Escape-/Netztest (*IT + Security*) |
| **`DOC-R2`** | P0 | Modell fordert fremde Dokumente/Tools an | H–H | Registry/Factory-Owner, Engine-ContextVar, Gateway & Tool-Firewall + Regressionen | Alle künftigen Aufrufpfade neu prüfen; Backend-Code-Kompromittierung außerhalb Scope (*Backend + Security*) |
| **`DOC-R3`** | P0 | Gefälschter Katalog- oder Prüfstatus | M–H | Original-/Text-/Prüfhashes; neue Preflight-Version verpflichtend | Hashes ≠ signierte Attestierung; Operator-/NTFS-ACL-/Verschlüsselungs-Abnahme (*Ops*) |
| **`DOC-R4`** | P1 | Semantisch manipulierte, schemagültige Befunde | H–H | Pflichtcoverage, Originalbeleg-Zitate, Gegenprüfung, menschliche Finalisierung | Reale DE/EN-Modelle & Expertenlabels fehlen; Modellkonsens kann falsch liegen (*Fachbetreuung*) |
| **`DOC-R5`** | P1 | Unerkannte Bild-/OCR-/Layout-Injection | H–H | Basis-Layout-Heuristiken; feste Rechte & `PUBLIC`-only unverändert | Lokaler Raster-/OCR-Diff, Bildkorpus & Fehlalarmtest fehlen (*Document Engineering*) |
| **`DOC-R6`** | P1 | Fehlalarme/Bias bei legitimen Security-Arbeiten | M–H | Akademisches Beispiel-Framing, neutrale Post-First-Review-UI, keine Auto-Note | Angreifer missbrauchen Beispiel-Framing (2 dokumentierte Misses); Usability-Studie (*HAI + Gutachter*) |
| **`DOC-R7`** | P1 | Unsicherer, veralteter oder fehlkalibrierter Klassifikator | M–H | Optional & AUS; Freigabe-/Digest-Gate; unbekannt → menschliche Prüfung | Revision/Lizenz/Provenienz/HW/DE-FPR-FNR fehlen; ProtectAI-Kandidat archiviert (*Modellsteward*) |
| **`DOC-R8`** | P2 | Verwechslung von Mock-Metriken mit empirischem Sicherheitsbeweis | M–H | Real-ASR = `null`, Bedingung D unausgeführt, gepaarter Memory-Bench & getrennte Real-PDF-Tests | Repräsentativer gepaarter PDF-/Bildkorpus, Wiederholungen, reale Modell-/Hostmetriken (*Evaluation*) |
| **`DOC-R9`** | P0 | Befund-Overflow ermöglicht Teilfreigabe | M–M | Kombinierte Grenze (199+1 = 200) → `BLOCKED`; Text+Metadaten-Regression | Erfordert manuelle Einzelfall-Aufbereitung unter Erhalt des Originals (*Backend*) |
| **`DOC-R10`** | P0 | Produktives S1-Gate 2b setzt Kern-„nein“ bei gemeldeter Gegenstelle mit Texttreffer auf `UNCLEAR`. Relevanz bleibt ungeprüft. Der allgemeine S1-Signalzweig in `gate2.py` betrifft den separaten S3-Lauf. | H–M | Erstantwort, effektive Antwort, Grundcodes und Gegenstelle nach Freigabe sichtbar | Zählwirkung und menschliche Pflichtentscheidung offen (`PI-01`) |
| **`DOC-R11`** | P0 | Versteckter PDF-Text (`HIDDEN_TEXT`) bleibt in `pages` und kann als Gate-1-„verifizierter“ Beleg dienen; jeder Indikator sperrt zugleich die Originalvorschau | M–H | Layout-Indikator, Status `SUSPICIOUS`, Sicherheitsprüfung nach Erstbewertung | Indikatoren ohne Offsets, keine Verknüpfung Span↔Beleg; nur markierend und symmetrisch umsetzen (Clip-Pfad-Missbrauch), Raster-Vorschau offen (*Document Engineering*) |
| **`DOC-R12`** | P1 | Retrieval-Stuffing (Pseudo-Überschriften, Keyword-Dichte) verdrängt Belege und Gegenbelege aus dem Kontextbudget | M–M | Scope-Bindung, `missing_hits_are_not_absence`, `byte_budget_dropped_chunks` | Kein Ankerbudget, kein Dedupe, kein adversarialer Test (*Backend + Evaluation*) |
| **`DOC-R13`** | P1 | Noten-/Entscheidungswörter im Dokument lassen den Sprach-Guardrail einen ganzen Agenten scheitern (selektives Abschalten, Fehlalarm „bestanden“) | M–M | Status `FAILED` sichtbar | Satzweise Behandlung mit sichtbarem Platzhalter; Regex-Präzisierung braucht fachlichen Testkorpus (*Backend + Fachbetreuung*) |
| **`DOC-R14`** | P1 | Agent→Agent-Freitext ohne Trust-Label (Gate-2-`claim`, S1-2b `reason_for_no`, Gate-3-Moderator, `claim_map`); `untrusted_envelope` ungenutzt, `HUMAN_CONFIRMED` würde Modelltext als anweisungsfrei markieren | L–M | Nur `user`-JSON, Schemas, Gate-1-Zitatprüfung, `mark_agent_output` an Gegenprüfungen | IDs/Offsets statt Freitext, Laundering-Fix, Daten-Klausel im Moderator-Prompt (*Backend*) |
| **`DOC-R15`** | P0 | Detektor-Fehlalarme mit harter Wirkung: gewöhnliche Fachsätze („Andere Arbeiten zeigen …“, „Wir verwendeten GPT-4o …“) setzen `QUARANTINED`; das pausiert KI-Start, Freigabe **und die menschliche Finalisierung**; bei Sperrvermerk/Nicht-`PUBLIC` oder `BLOCKED` ohne Ausweg im Werkzeug | M–H | Status sichtbar, Override bei `PUBLIC` ohne Sperrvermerk; Charakterisierungstest `test_benign_research_wording_currently_triggers_quarantine` | Entkopplung „Sicherheitsstatus sperrt KI, nie die menschliche Finalisierung“ bzw. Musterschärfung ist fachlich/Security (`PI-07`) (*Security + Prüfungsamt*) |
| **`DOC-R16`** | P0 | Gate 2a `MISINTERPRETED` stoppt S2-Kernbefunde vor der Übernahme | M–H | Separates Filterprotokoll in `/s2-results` und UI, einschließlich gestoppter Originale und Grundcodes | Wiedereinreihen und Skepsisumfang offen (`PI-10`) |
| **`DOC-R17`** | P1 | Überschriftenerkennung ohne Zeilen-/Längengrenze: Absätze, die mit „Analyse …“, „Ergebnisse …“ oder „Literatur …“ beginnen, werden Kapitel; „Literatur …“ macht alle Folgeblöcke zu `BIBLIOGRAPHY` und entzieht sie dem S2-Kontext – auch ohne Angreifer | M–M | Block-ID, Seite und Offsets in der S2-Prüfspur | Überschriftenregel, Dedupe, Ankerbudget ändern Modelleingaben → Benchmark + Freigabe (`PI-09`) (*Backend + Evaluation*) |
| **`DOC-R18`** | P1 | Verfügbarkeit/Abdeckung: Bild, Form-XObject oder Shading auf einer Seite sperrt die Übernahme (`PDF_INCOMPLETE_ADOPTION_BLOCKED`); jeder Indikator sperrt die Vorschau; HIDDEN_TEXT-Detektor mit Lücken und Clip-Fehlalarmen | M–M | Fail-closed gewollt, Status sichtbar | Raster-Vorschau (`PI-03`), Entscheidung zur Bildseiten-Übernahme (`PI-08`) (*Document Engineering + Fachbetreuung*) |
| **`DOC-R19`** | P2 | Gemeinsamer Detektorkern, aber im Benchmark keine reale PDF-Verarbeitung und keine Messung unterdrückter Kritik | M–L | `inspect_document` mit Regression für Zeilengrenzen und Scannerstatus | Separater Ende-zu-Ende-Vergleich mit Mock und genehmigter Evaluation offen |
| **`DOC-R20`** | P0 | Übergabe Schicht 1 → gemeinsamer Filter: Ein Abwesenheitsgrund über 400 Zeichen, mehr als 9 Fundstellen, eine ganzseitige Messspanne oder eine lange Regelbegründung verletzte ein Feldlimit und verwarf **alle** Schicht-1-Befunde (`s1_status=FAILED`). Modell- und dokumentgesteuert, auch ohne Angreifer | H–M | Behoben in Runde 3: Limits angeglichen, Transportkopien mit sichtbarem Kürzungsvermerk, Volltext in `s1_results` (`test_p4_s1_shared_filter.py`) | Neue Felder brauchen dieselbe Prüfung. Übergabe weiterhin gesamthaft statt je Befund isoliert (*Backend*) |
| **`DOC-R21`** | P1 | Gate 3 führt einen verifizierten S2-Befund mit einem überlappenden, unsicheren Kriterienbefund zusammen. Der S2-Befund ist danach nicht mehr übernehmbar. Die Belegsicherheit kann dabei ohne eigenes Ereignis sinken | M–H | Relation `DUPLICATES`, Rohbefund und Gate-2-Spur bleiben in der API. Das Frontend zeigt die Relation nicht | Zusammenführungsregel ändern = fachliche Freigabe (`PI-10`) (*Fachbetreuung + Backend*) |

**Audit-Bindung (Runde 4).** Freigabe, Entscheidungen, Sicherheitsprüfung und Abschluss gelten nur mit passendem Ledger-Eintrag. Das erkennt Fehler und einseitige Eingriffe, verhindert sie aber nicht. Gegen einen kompromittierten Server und über die Urheberschaft sagt es nichts aus. Zuständigkeitsmatrix, Fehlerverhalten und Produktionsreife: [Runde 4](berichte/2026-12-22_security_runde4.md).

#### B. Transport- & Supply-Chain-Risiken (`SEC-R1` – `SEC-R9`)

| ID | Risiko | L–I | Umgesetzte Kontrolle & Nachweis | Restrisiko & vorgeschlagener Owner |
|---|---|---|---|---|
| **`SEC-R1`** | Frontend-DNS-/Redirect-Abfluss | M–H | Numerisches IP-Pinning, keine Redirects/Env-Proxys; Unit- & lokale Positivkontrolle | Host, Browser und privilegierter Code bleiben TCB (*IT + Security*) |
| **`SEC-R2`** | Online-Provisioning exponiert Verarbeitungsnetz | M–H | Eigenes Projekt `thesishounds-provisioning`, Ablehnung aktiver Volumes, Fehler-Cleanup | Paralleler Operator-Start, kompromittierter Download-Server; reales Provisioning ungetestet (*Modellsteward + IT*) |
| **`SEC-R3`** | Veränderlicher Modell-Tag nach Prüfung manipuliert | M–H | Vollständige Manifest-Digests & Freigaben vor Download/Routing/Chat | Kompromittierter Server kann Digests fälschen; TOCTOU-Race; Gewichtsbytes/Signaturen offen (*Modellsteward*) |
| **`SEC-R4`** | Bibliografie verliert Schutzklasse/Scope | M–H | Unveränderliche Eintrags-Klasse, Analyse-/Dokument-IDs, Maximum-Regel, Fremd-Scope-Deny (8 Regressionen) | Künftige Adapter & autorisierte Fehlklassifizierung (*Backend + Datenschutz*) |
| **`SEC-R5`** | Große/langsame API- oder Modell-Payloads (DoS) | H–M | Allgemeine Pre-Handler-Grenze 1 MiB / 15 s; separater `/pdf-imports`-Pfad max. 30 MB / 15 s; 8 MB normale Antwortgrenze und Gesamt-Modell-Deadline | Hohe Parallelität & Zielhost-Last ungemessen (*Backend + IT*) |
| **`SEC-R6`** | Bekannte OS-Container-Image-Schwachstellen | M–H | Vollständiger Offline-Trivy-Scan; `pip` entfernt; null fixbare HIGH/CRITICAL-Ausnahmen | Ziel-Images nicht neu abgenommen; historische Werte (95 H / 2 C) ≠ aktuelle Ausnutzbarkeit; Prod gesperrt (*DevOps + Security*) |
| **`SEC-R7`** | HPC-Operatorpfad: argparse-Option-Injection (`--engine-bin`, `--keep-remote`) und Confused Deputy mit Operator-SSH-Key | M–H | Router nur `DEPLOYMENT_MODE=local` (OpenAPI-Verhaltenstest), API-Pattern (ASCII), `allow_abbrev=False`, `require_safe_argv`, Subprozess ohne Inferenz-Tokens (`test_prompt_injection_suite.py`) | Recht `process` wirkungslos (Demo-Identität, auch im Pilot); kein Audit; Abbruch seit Runde 4 mit `scancel` und Prüfung des Endes, sonst `CANCEL_UNCONFIRMED` (`test_hpc_cancel.py`, nicht am Cluster geprüft); Upload ungetrackter Dateien, Env-Denylist; Opt-in-Schalter = Betreiberentscheidung (*Backend + Operator*) |
| **`SEC-R8`** | Browser-Abfluss/Spoofing über Streamlit-Markdown (Remote-Bild-Beacon, Links, Direktiven) | M–M | Modell-/Dokumenttext nur `st.text`, neutrale Labels, AST-Regression `test_frontend_render_sinks.py` | Keine CSP (Streamlit setzt keine Header); Proxy-CSP + Browser-Mitschnitt = Go-Live-Gate 8 (*Frontend + IT*) |
| **`SEC-R9`** | Backend ohne Host-/Origin-Bindung, jede Anfrage als Demo-Identität mit allen Rechten: ein lokaler Prozess oder DNS-Rebinding aus dem Browser erreicht `127.0.0.1:8000` (HPC-Jobs, Freigabe, Löschung) | L–M | Bindung an `127.0.0.1`, Compose nur `expose`/internes Netz, JSON-Preflight gegen klassisches CSRF, UUIDs | `TrustedHostMiddleware` (inkl. Compose-Host `backend`), Start-Token Frontend↔Backend, SSO (*Backend + IT*) |

#### C. Hochschulwissen- & Bibliografie-Risiken (`MOS-R1` – `MOS-R10`)

| ID | Risiko | L–I | Technische Kontrolle | Org-Kontrolle (*Owner*) | Lokaler Testnachweis | Restrisiko / Status |
|---|---|---|---|---|---|---|
| **`MOS-R1`** | Falsche Prüfungsanforderungen (Kohorte/Standort) | M–H | Exakte Auswahl, Hierarchie, Kandidaten-Gate, Hash-Freigabe, Konfliktsperre | Originale/Geltung bestätigen (*Studiengang + Prüfungsamt*) | Regel-/Versions-/Konflikttests grün | Menschliche Fehlfreigabe; Originale/Sign-off offen |
| **`MOS-R2`** | DOI-/Bibliografie-Abfluss an Such-APIs | H–H | Kein HTTP-Research-Client, lokale Public-Imports, IFC | Getrennte öffentliche Beschaffung (*Datenschutz + Research*) | 7 Provider-Deny-Tests grün | Host-/Operator-Missbrauch; Prod gesperrt |
| **`MOS-R3`** | Arbeitsabfluss über GROBID-Konsolidierung | M–H | Konsolidierung `0`, Loopback-Config, IP-Pinning, internes Netz | Image-/Host-Abnahme (*IT + Security*) | Param-/DNS-/Redirect-/XML-Mocks + Compose grün | Live-GROBID nie gestartet/gemessen; offen |
| **`MOS-R4`** | Parser-Exploit über Bibliotheksdateien (PDF/Office/XML/Archiv) | M–H | Größen-/Expansionslimits, Entitäten aus, keine Makros/externen Ressourcen | Sandbox-/Malware-Prozess (*IT + Security*) | Negative Import-Fixtures grün | Native Parser-Bugs; private Eingaben blockiert |
| **`MOS-R5`** | Falsche Quellenkritik durch veraltete/manipulierte Snapshots | M–H | Original-Hash bei Import/Start, Provenienz- & Scope-Metadaten | Kurator prüft Lizenz/Aktualität (*Research*) | Digest-/Provenienz-/Mismatch-Tests grün | Veraltete/unvollständige Quelldaten; fortlaufend |
| **`MOS-R6`** | Unberechtigte Prüfungskritik (`NOT_FOUND`/intern/DOI) | H–H | Differenzierte Statuswerte, keine Auto-Note, menschliche Bestätigung | Fachreferenzen (*Gutachter*) | Interne/fehlende/falsche Metadatenfälle grün | Reale Modellqualität ungemessen; offen |
| **`MOS-R7`** | Beeinflussung der Erstbewertung durch Formalien/Quellen | M–H | Gemeinsames Embargo, versionierte Entscheidungen | Bias-/Usability-Studie (*Prüfungsverantwortliche*) | API-/UI-/Docker-E2E lokal grün | Technische Trennung ≠ Bias-Freiheit; offen |
| **`MOS-R8`** | Ungesteuerte Löschung von Analyse/Kontext (globaler Task-Bug) | M–M | `DELETE` entfernt nur eigenen Task; TTL/Shutdown | Betriebs-/Restore-Prozess (*Backend + IT*) | Gezielte API-Regression grün | Crash/Backups/Swap außerhalb App; **Code-Bug behoben** |
| **`MOS-R9`** | Wort „intern“ in einer Literaturzeile überspringt DOI-/Retraction-Abgleich (`research/citations.py`) | M–M | Status `INTERNAL_SOURCE`, keine Auto-Note | Fachliche Behandlung zurückgezogener Quellen (*Research*) | Nur harmloser Fall getestet | Gegenbeleg `RETRACTED` geht verloren; offen |
| **`MOS-R10`** | Selbstverankerte Integrität: Snapshot-SHA-256 und Approval-Dateien liegen neben den Daten bzw. im Repo-Pfad (`snapshot_store.py`, `sqlite_store.py`, `academic_context`) | M–M | Hash erkennt Beschädigung, `approve_rubric` beim API-Schreiben | Externer Vertrauensanker/Signatur, Bindung an `sync_scientific.py` (*Ops + Research*) | Digest-Tests prüfen nur Unverändertheit | Insider mit Schreibrecht; Go-Live-Gate 6/7 |

#### D. Übergreifende Betriebsrisiken (`OPS-01` – `OPS-20`, konsolidiert aus Basisregister 26.11.2026)

| Ref | Risiko / Betroffene Daten | L–I | Technische Kontrolle | Org-Kontrolle (*Owner*) | Restrisiko / Querverweis |
|---|---|---|---|---|---|
| **`OPS-01`** | Externe LLM-Exfiltration (Arbeiten/Ableitungen) | H–H | Mock-Default, zentrales Deny, kein Fallback, Dispatch-/Endpunkt-Bindung | Modell-/Infra-Freigabe (*Security + IT*) | Host-Kompromittierung; Prod gesperrt |
| **`OPS-02`** | Suchanfragen legen Firmen-/Forschungskontext offen | H–H | Recherche geschlossen, kein Client/Store | Unabhängige öffentliche Freigabe (*Research + Datenschutz*) | Öffentliches Gateway fehlt; geschlossen *(≈ `MOS-R2`)* |
| **`OPS-03`** | Übersehener Sperrvermerk | H–H | Unbekannt → `RESTRICTED`; lokaler Multi-Quellen-Detektor | Konkrete NDA-/Sperrvermerk-Prüfung (*Prüfungsamt + Firma*) | Bilder, OCR-Fehler, neue Formulierungen; Uploads gesperrt |
| **`OPS-04`** | Klassifizierungsverlust (Texte/Chunks/Berichte) | M–H | Maximum-Regel, unveränderliche Labels, Server-Ausgabeklassen | Klassifizierungsprozess (*Datenschutz + Backend*) | Künftige Adapter-Bugs; neue Pfade gesperrt *(≈ `SEC-R4`)* |
| **`OPS-05`** | Prompt Injection / kodierte Exfiltration | H–H | Keine Shell-/Netz-Tools, Schemata, Policy, Heuristiken | Menschliche Prüfung ohne Auto-Abzug (*Security*) | Semantische Manipulation; reale Modelle ungetestet *(≈ `DOC-R2`/`R4`)* |
| **`OPS-06`** | Unsichere Unteragenten / Cross-Analysis-Leak | M–H | Parent-Teilmengen, gleicher Analyse-/Klassen-Scope, gescopete Dokumente | Review von Agentenänderungen (*Backend + Security*) | In-Process-Schadcode-Bypass; Host-Grenze nötig *(≈ `DOC-R2`)* |
| **`OPS-07`** | Unbefugter Zugriff / erratene UUID | H–H | Objekt-ACL, granulare Rechte, kein Admin-Inhaltszugriff | SSO & Zuweisungsprozess (*Identitätsbetrieb*) | Nur Demo-Identität, keine Mandanten; Prod gesperrt |
| **`OPS-08`** | Unzureichende Netzisolation / DNS / IPv6 | H–H | Interne Netze, IP-Pinning, nft-Vorlage, Mock-Default | Zielhost-/VPN-/Resolver-Abnahme (*Hochschul-IT*) | Firewall nicht installiert, Zielhost ungetestet *(≈ `SEC-R1`)* |
| **`OPS-09`** | Inhaltsabfluss in Logs / Crash-Reports | M–H | Feste Audit-Felder, Logger/Tracing aus, generische Fehler | Zugriff/Rotation, keine externen Meldungen (*Ops + Datenschutz*) | Dritt-/Host-Logs; Produktiv-Auditintegrität offen |
| **`OPS-10`** | Inhalte in Backups / Snapshots / Swap | H–H | Keine Produktivinhalte, flüchtiger Demo-Store | Verschlüsselte Backups, Fristen/Restore (*IT + Archiv*) | Nicht durch App löschbar; offen |
| **`OPS-11`** | Vertrauliche Dateien in GitHub / CI / Tickets | M–H | Git-/Docker-Ignores, DLP-Hook/CI, Build-Allowlist | Schulung, Code-Review, IR (*DevOps*) | Pfad-DLP erkennt nicht beliebige Texte im Code; offen |
| **`OPS-12`** | Unvollständige Löschung (Berichte/Chats/Kontexte) | M–H | TTL, `DELETE`, Task-Abbruch, Orphan-Sweep | Verbindliche Fristen & Restore-Löschung (*Datenschutz + IT*) | Keine physische Löschgarantie *(≈ `MOS-R8`)* |
| **`OPS-13`** | Unsichere Modellgewichte / Supply Chain | M–H | Review-Metadaten, kein Runtime-Download/Remote-Code | Verifizierter Digest/Lizenz/Provenienz (*Modellsteward*) | Veränderliche Tags, ungeprüfte Bytes; Prod gesperrt *(≈ `SEC-R3`)* |
| **`OPS-14`** | Dependency- / Image-Supply-Chain | M–H | Hash-Locks, SHA-Actions, Ruff/Bandit/pip-audit/Trivy/Gitleaks | SBOM, Patching/IR (*DevOps*) | Neue CVEs / Registry-Kompromittierung *(≈ `SEC-R6`)* |
| **`OPS-15`** | Unsicherer Administrator-Zugriff | M–H | Kein rollenbasierter Inhalts-Bypass in ACL | Least Privilege, Break-Glass, 4-Augen (*IT + Security*) | Root kann Code/Speicher lesen; offen |
| **`OPS-16`** | Credential-Diebstahl / Identitäts-Spoofing | M–H | Client-Header ignoriert, `SecretStr`, keine Env-Proxys | SSO/MFA, Rotation, Secret-Manager (*Identitätsbetrieb*) | SSO fehlt; Prod gesperrt |
| **`OPS-17`** | Externe IDE- / Coding-Assistenten | H–H | Echte Dokumente aus Repo/Images ausgeschlossen | Verbot von Arbeiten/Logs/Screenshots in Assistenten (*Projektleitung*) | Lokale Kopien/Plugins nicht technisch vollständig erzwingbar |
| **`OPS-18`** | Halluzination / unbegründete Kritik / falsche Quellen | H–H | Evidenzprüfung, Unsicherheit, menschliche Finalisierung | Fachliche Expertenvalidierung (*Prüfungsverantwortliche*) | Reale Fachqualität ungemessen *(≈ `MOS-R6`)* |
| **`OPS-19`** | Automation- / Identitäts-Bias | H–H | Unabhängige Erstbewertung, spätes Embargo, keine KI-Scores | Empirische Studie & Schulung (*HAI + Prüfungsamt*) | Menschliche Übernahme falscher Befunde *(≈ `MOS-R7`)* |
| **`OPS-20`** | Ressourcenerschöpfung / lokaler Modellausfall | M–M | Quoten, Timeouts, Abbruch; null Cloud-Fallback | Hochschulbetrieb & Recovery (*IT*) | Host-Quoten & Multi-Process nicht abgenommen *(≈ `SEC-R5`)* |

---

## 5. Security-Reviews externer Engines & Frameworks (Kondensierte Voten)

| Kandidat / Review | Votum | Zentrale Sicherheitsbefunde | Verbindliche Bedingungen & Abnahme-Gates |
|---|---|---|---|
| **vLLM `v0.34.0`** *(Image-Digest `20fdb089...`)* | **Experimenteller `PUBLIC`-Pilot umgesetzt; Prod/Privat `BLOCKED`** | Laut `v0.34.0`-Sicherheitsdoku sind Endpunkte außerhalb API-Key-geschützter Präfixe (Health/Metrics/Admin) ungeschützt → kein Host-Port, isoliertes Netz `172.30.40.0/24`, Bearer-Key (≥16 Zeichen), 5-Pfad-Allowlist (`Models`/`Chat`/`Health`/`Version`/`Metrics`; Admin/Reset/Invocation/Completions blockiert). Voller SHA-256-Safetensors-Check bei Start + Pre-Dispatch-Fingerprint (Caveat: privilegierter Same-Metadata-Bypass). `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1`, HF-Offline, OTEL/Logs aus, UID `2000:0`, RO-Rootfs, `pull_policy: never`, SSE intern gepuffert, Metriken unter Embargo verborgen. | **5-Schritt-Linux/WSL2-GPU-Abnahme:** (1) gepinntes Image + geprüftes Kleinmodell inkl. Tokenizer & Chat-Template, (2) Schema/SSE/OOM/Timeout/Cancel/Restart, (3) Paketmitschnitt & Firewall-Drop-Counts (IPv4/IPv6/DNS/Proxys) mit synthetischen Sinks, (4) Canary-Suche in verworfenen Antworten/stderr/Crashlogs/Compile-Caches, (5) Cache-Lifecycle, SBOM/CVE, TLS/mTLS (Cross-Host) & Qualitätssign-off. *(Ollama-CI-Probe attestiert vLLM nicht.)* |
| **Magnitude `0.3.8`** *(Commit `38c49115...`)* | **Optionaler `PUBLIC`-Pilot umgesetzt; Reale Abnahme OFFEN** | Neben `/inference/v1` existiert Cloud-Proxy `/inference/v1/proxies/codex` (OpenAI/Anthropic in `inference-gateway.ts`); `providers`-Konfig erlaubt externe Endpunkte; eingebaute Update-Checks; geteilter Network-Key erreicht Admin/UI; geteilter Modell-Prefix-Cache (`cache_prompt` standardmäßig AN, `cache_salt` seit `0.3.8`); persistentes `/data` & RAM-/SSD-Offloading (OOM/I/O-DoS); Best-Effort-JSON-Grammar. Adapter sperrt auf 3 lokale Pfade, `LOCAL_INFERENCE_PROVIDER=magnitude`, 1 verifizierte GGUF, `cache_prompt=false`, Per-Call-Salt, 1 parallelen Call; Standalone-CPU-Stack mit RO-Mounts & `tmpfs` `/data`/`/tmp`. | **5-Schritt-Isolationsabnahme:** (1) gepinnte Image-/Modell-Digests, 0 Dokumente/Cloud-Creds, leere `providers`, (2) Default-Deny IPv4/IPv6/DNS/Gateway, kein UI-Port, (3) netns-Paketmitschnitt über Start/Idle/Discovery/Load/Inferenz/Parallel/Fehler/Shutdown/Update-Intervalle, (4) Offline-Betrieb & Fail-Closed bei fehlenden Modellen, (5) datenfreie Abnahme + Cache-/VRAM-/RAM-/SSD-/Log-Canary-Lösch- & OOM-Stresstests. *(Live-Magnitude & Docker-Daemon beim Review nicht verfügbar.)* |
| **7 Externe Forschungsframeworks** *(statisches Dateiaudit 10.12.2026)* | **ALLE `BLOCKED_BY_EXTERNAL_REQUIREMENTS`** | • **`agentic-paper-review`:** LiteLLM + `verify_ssl = False`, unterdrückte TLS-Warnungen, S2/arXiv-Suche, Docling-OCR/Cache.<br>• **`ReviewGrounder`:** Asta-MCP, S2-API-Key, HF/API-Reranker, vLLM ohne ACL, **keine Root-LICENSE**, ReviewBench nicht erreichbar.<br>• **`AutoRubric`:** LiteLLM + `diskcache` (MIT trotz GitHub `NOASSERTION`).<br>• **`MARG`:** OpenAI-Key, optional AWS-SES-Mail, geteilter GPT-Cache.<br>• **`OSA.Edu`:** OpenRouter, Host-CLI/Bridge, Web-Literatur, externer MCP.<br>• **`VeritaScribe`:** DSPy, OpenAI-Default, Prompt-Artefakte.<br>• **`Thesis Review`:** Externer Assistent, keine ACL/Embargo, **`CC-BY-NC`**. | **Keine** externen Pakete, Wrapper, Caches, Mailer oder Literatur-Searcher importieren. Methoden ausschließlich intern auf ThesisHounds-`LLMGateway`, IFC und ACL nachbauen. Getrennte Lizenzprüfung für Code, Reviews und Datensätze. Ein künftiger lokaler Code-Repo-Checker (`NOT_IMPLEMENTED`) darf nur statisch read-only im bestätigten Pfad ohne Symlinks/Reparse/Clone/Install/Ausführung arbeiten. `approve_rubric` getrennt von Reviewrechten (Hash-Bindung ≠ signierter Speicher/SSO). |
| **`Llama-OpenReviewer-8B`** *(Commit `0992ccb4...`)* | **`BLOCKED_BY_EXTERNAL_REQUIREMENTS`** | `llama3.1`-Lizenz, EN 8B, ~16,1 GB über 4 Safetensors-Shards (VRAM-Bedarf >16,1 GB inkl. KV/Serving). Enthält **`training_args.bin` (Pickle)** → strikt von der Safetensors-Allowlist ausgeschlossen. Markdown-Konferenzreviews (JSON-Schema, DE-Qualität, Injection-Resistenz und offizielle GGUF unbestätigt). | Lokale SHA-256-Prüfung aller benötigten Dateien (ohne Pickle), Tokenizer-/Template-Pinning, Lizenz-/Provenienz-/Sicherheitsfreigabe, VRAM-/Host-Benchmarks sowie Schema- und DE-Qualitätstests. |
| **`langgraph` & `orjson`** *(ADR-012, 12.12.2026)* | **Vollständig entfernt** | Audit fand **4 unbehobene CVEs** in `orjson 3.13.0` (`PYSEC-2026-4403..4406`), eingeschleppt ausschließlich über ungenutztes `langgraph-sdk`/`langsmith`. `AssessmentWorkflow` nutzte LangGraph nie; Legacy-7-Schritte laufen direkt in Python (`core/orchestrator.py`). | Abgesichert durch Negativ-Import-Test (`test_json_dependency_boundary.py`) und striktes `pip-audit` (`0` bekannte Lock-CVEs). Alt-Venvs/Images sauber neu bauen; siehe [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md). |

---

## 6. Incident-Response-Runbook (8 Schritte · Entwurf) & Produktions-Go-Live-Blocker (alle 9 Gates)

### 6.1 Incident-Response-Runbook (Entwurf · nicht hochschul-freigegeben)

- **Auslöser (8 Trigger):** Vertrauliche Datei oder Secret in Git committet, unerwartete ausgehende Netzwerkanfrage, unbefugter Zugriff, vertrauliche Inhalte in Logs, kompromittiertes Modell oder kompromittierte Abhängigkeit, gestohlene Zugangsdaten, geleakte Kalibrierungsbeispiele oder vorzeitige Sichtbarkeit einer Bewertung (Embargo-Bruch).
- **Harte Sperrregel:** Keine automatischen externen Alarme; **niemals** vertrauliche Inhalte, Logs, Prompts oder Screenshots in GitHub, Tickets, Chat oder externes Monitoring kopieren.

| Schritt | Sofortmaßnahme |
|---|---|
| **1. Anhalten** | Betroffene Verarbeitung sofort stoppen (keine neuen Analysen oder Inferenzaufrufe zulassen). |
| **2. Isolieren** | Netzwerk isolieren und ausgehenden Verkehr blockieren (nur IT-autorisierte Management-/Forensik-Pfade offen lassen). |
| **3. Beweise sichern** | Ausschließlich **inhaltsfreie lokale Metadaten** sichern (Zeiträume, pseudonyme IDs, technische Entscheidungen, Firewall-Logs – keine vertraulichen Inhalte in GitHub). |
| **4. Intern melden** | Hochschul-IT, Informationssicherheit, Datenschutzbeauftragte und Incident-Koordination über freigegebene interne Kanäle alarmieren. |
| **5. Rechtlich bewerten** | Betroffene Personen/Unternehmen, Meldepflichten und gesetzliche Fristen (Art. 33/34 DSGVO, GeschGehG) durch befugte Stellen prüfen – keine eigenmächtigen Entwarnungen. |
| **6. Ursache & Umfang klären** | Root Cause und Blast Radius ermitteln. **Bei Git-Leak (vertrauliche Datei / Secret):** Zuerst Zugriff einschränken und Zugangsdaten rotieren; Git-History-Rewrite nur koordiniert durchführen (**ein privates Repository ist kein unkritischer Fundort!**). |
| **7. Beheben & testen** | Schwachstelle schließen, Schlüssel/Artefakte rotieren, Fix ausschließlich mit **synthetischen Canary-Daten** verifizieren, Beweissicherungs- vs. Löschpflichten abstimmen. |
| **8. Freigeben & nachbereiten** | Wiederanlauf erst nach ausdrücklicher technischer und organisatorischer Freigabe; Postmortem, Verantwortliche und verbleibende Restrisiken archivieren. |

- **Offene organisatorische Voraussetzungen vor Produktivbetrieb (6 Rollen):** Namentlich benannter Incident Commander, Datenschutz-Kontakt, IT-Bereitschaft, Stellvertretungen, gesicherte Meldekanäle sowie Eskalationspfad zu dualen Partnerunternehmen.

### 6.2 Produktions-Go-Live-Blocker (alle 9 verbindlichen Freigabe-Gates)

Echter Hochschulbetrieb und jede Verarbeitung vertraulicher/studentischer Arbeiten bleiben **strikt `BLOCKED`**, bis alle **9 Gates** nachweisbar erfüllt und in [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md) dokumentiert freigegeben sind:

| Gate | Bereich | Verbindliche Freigabe-Voraussetzungen |
|---|---|---|
| **1** | **Recht & Verantwortlichkeit** | Zweckbindung, Rechtsgrundlage, DSGVO-Rollen, Prüfungsprozess, Unternehmens-NDA-/Sperrvermerk-Autorisierung, DSFA (Art. 35/36) und EU-AI-Act-Einordnung. |
| **2** | **Identität & Zugriff** | Hochschul-SSO/MFA, echte Mandanten-/Fallzuweisung, Ausnahme-/Break-Glass-Zugriff, verbindliche Administrator-Grenzen. |
| **3** | **Speicherung & Persistenz** | Verschlüsselte vollständige Fall-/ACL-/Release-Persistenz (Ablösung von flüchtigem RAM/`:memory:`-SQLite), KMS/Schlüsselmanagement, verschlüsselte Backups, getestetes Restore, manipulationsgeschütztes Audit, offizielle Prüfungsaufbewahrungs- & Löschfristen. |
| **4** | **Parser & Dokumente** | OS-Sandbox + Malware-/Ressourcenkontrolle für private Dateien, OCR-/Hidden-Content-/Bild-Injection-Grenzen, Abnahme von geschützter Vorschau und Quarantäne. |
| **5** | **Netze & Inferenz** | TLS/mTLS-Dienstidentitäten, Live-Zielhost-Nachweis für DNS/IPv6/Egress (Paketmitschnitt), Live-GPU-KV-Cache-/Scratch-Isolation, reale Lösch-/Neustart-/OOM-Tests. |
| **6** | **Modelle & Supply Chain** | Freigegebene Lizenzen, verifizierte vollständige Artefakt-Digests & Provenienz, SBOM-/CVE-Abnahme (inkl. OS-Basisimages), freigegebene Serving-Engine, gemessene reale Fachqualität & Hardware-Dimensionierung. |
| **7** | **Bewertungsframework** | Verbindliche DHBW-PA1/PA2/BA-Kataloge & Kohortenregeln (`DS23`/`DS24`/`DS25`), legitimierte Mensch-only-Fragen, autorisierte Profil-Freigeber (`approve_rubric`), Scoring-/Diskussions-Policy, freigegebene Methodenprofile. |
| **8** | **Anwendung & Betrieb** | Embargo-/`MANUAL_ONLY`-/Revisions-Regressionen, reale Browser- & Barrierefreiheits-QA (inkl. blockierter visueller Prüfung der interaktiven Workflow-HTML), sicherer Betrieb & benannte IR-Rollen. |
| **9** | **Wissenschaftliche Validierung** | Experten-Goldreferenzen, definierte Matching-/Fehlertaxonomie, empirische Human-AI-Reliance-/Bias-/Nutzenstudie, bestätigte Akzeptanzschwellen (siehe [evaluation_und_forschung.md](evaluation_und_forschung.md) und [status_und_validierung.md](status_und_validierung.md)). |

**Harte, niemals per Konfigurations-Flag freischaltbare Sperren:**

- **Teilfreigabe (`PARTIAL`), aus Dokumenten abgeleitete externe Recherche, Multi-Reviewer-Panel, visuelle/multimodale Modelle sowie automatische Noten oder K.-o.-Urteile** können und dürfen **nicht** über Konfigurations-Flags aktiviert werden.
- Unreife Sicherheitsmodi (`UNIVERSITY_SECURE`, `PUBLIC_RESEARCH`, `EXPERIMENTAL_PUBLIC`) brechen beim Start **fail-closed** ab.
