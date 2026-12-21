# DHBW Mosbach – Quellen, Bewertungsprofile & Kriterienkatalog

> **Status:** Entwurf / Bestandsdokumentation · Abgleich **16.12.2026** (Quellenabruf **26.11.2026 UTC**, Katalog `0.3.1-entwurf` Stand **18.12.2026**).
> **Es wurde keine fachliche, rechtliche oder organisatorische Hochschulfreigabe erteilt.** Alle institutionellen Quellen, Kohortenprofile und Katalogregeln bleiben bis zur dokumentierten menschlichen Freigabe unverbindliche Kandidaten (`CANDIDATE` / `DRAFT`). Ein technisch freigegebener `AcademicContext` macht keine unbestätigte Hochschulquelle amtlich.

Dieses Dokument ist die kanonische Ground Truth für die Mosbacher Quellenprovenienz, die Profilauflösung (`InstitutionalRegistry`), den Operator-Import (`KnowledgeStore`) sowie die Struktur des 4/18/126-Kriterienkatalogs. Alle offenen Freigabeentscheidungen (`OF-01` bis `OF-14`, `E1` bis `E6`, `SCRUM-20`/`32`) werden gebündelt in [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md) geführt.

---

## 1. Siebenstufige Mosbacher Quellenhierarchie & Profilauflösung

Innerhalb des rechtlichen Rahmens der jeweils anwendbaren Studien- und Prüfungsordnung gilt für DHBW Mosbach eine strikte siebenstufige Rangfolge:

1. **Anwendbare Studien- und Prüfungsordnung (StuPrO)** (verbindlicher Prüfungsrechtsrahmen; konkrete Jahrgangs- und Übergangsvorschriften vom Prüfungsamt zu bestätigen).
2. **Studiengang DS/KI Mosbach für den konkreten Jahrgang** (höchste fachliche Priorität innerhalb der StuPrO).
3. **Mosbacher Bewertungs-/Gutachtenbogen** (Fassung `18.11.2020` vs. `09.01.2023` offen → `OF-12`).
4. **Ausdrücklich delegierte WI-Mosbach-Vorgaben** (DS-Seite erklärt die referenzierten WI-Richtlinien ausdrücklich auch für Data Science für maßgeblich).
5. **Fakultätsrichtlinie Fakultät Wirtschaft Mosbach** (Version 5.0, Stand 18.07.2023).
6. **DHBW-weite Ergänzungen** (z. B. Vertraulichkeitsmerkblatt).
7. **Allgemeine wissenschaftliche Standards** *(Vorgaben anderer DHBW-Standorte dienen höchstens als unverbindliche Orientierung und werden niemals automatisch verbindlich).*

### Exakte Auflösungsregeln (`InstitutionalRegistry.resolve`)

`InstitutionalRegistry.resolve` löst ausschließlich über das exakte Tripel **`(program, cohort, work_type)`** auf:

| Studiengang | Jahrgang | Arbeit | Öffentliche Kandidaten | Noch fehlend / Blocker |
|---|---|---|---|---|
| DS/KI Mosbach | `DS25` | `PA1` | DS-Seite, PA1-Paket, gemeinsames Formular, Fakultät 5.0 | StuPrO-/Versionsbindung, Konfliktentscheidung, menschliche Freigabe |
| DS/KI Mosbach | `DS24` | `PA2` | DS-Seite, PA2-Paket, gemeinsames Formular, Fakultät 5.0 | Wie oben; widersprüchlichen Moodle-Jahrgang (`DS23` im `DS24`-Abschnitt) klären |
| DS/KI Mosbach | `DS23` | `BA` | DS-Seite, BA-Paket & BA-Regeln 2026, gemeinsames Formular, Fakultät 5.0 | Dokumentkopf „Stand 2024“ vs. Titel „2026“ und Seitenzählung klären |
| DS/KI Mosbach | andere | alle | Kein übertragbares Profil | Originalvorgaben für genaue Kombination |
| WI Mosbach | alle | alle | **Kein eigenständiges Profil** | Programmeigene Bestätigung; DS→WI-Delegation ist **nicht reziprok** und legitimiert keine umgekehrte Profilübertragung |
| andere Standorte | alle | alle | Höchstens Orientierung | Niemals automatisch verbindlich |

**Verbindliche Auflösungs- und Isolationsinvarianten:**

- **Kein Cross-Cohort-Fallback & kein Kopieren zwischen Arbeitstypen:** Vorgaben aus `PA1` werden niemals still auf `PA2` oder `BA` übertragen; fehlende Kohortenprofile fallen nicht auf andere Jahrgänge zurück.
- **Kein automatisches „Latest“:** Existieren zwei freigegebene Profil- oder Kontextversionen für denselben Scope, wird nicht automatisch nach Datum oder Versionsnummer gewählt — es ist eine explizite Operator-Reconciliation erforderlich.
- **Aktivierungsblocker:** Unbekannte Gültigkeit, fehlende Prüfsumme, fehlende menschliche Freigabe oder offene Quellenkonflikte blockieren die Aktivierung. Menschliche Konfliktentscheidungen hängen zwingend am Profilhash und können den Prüfungsrechtsrahmen (Stufe 1) niemals überstimmen.
- **Verbergen nicht-öffentlicher Quellen:** Nicht-öffentliche Quellen werden im `DEVELOPMENT`-Katalog weder inhaltlich noch als Metadaten ausgegeben; eine behauptete höhere Clearance öffnet diesen Bestand nicht.
- **Ablageorte im Repository:** Die drei öffentlichen Mosbacher Kandidatenprofile liegen unter `config/institutions/dhbw/mosbach/data_science_ai/profiles/{pa1,pa2,ba}.yaml` (das Verzeichnis `config/institutions/dhbw/mosbach/wirtschaftsinformatik/` enthält bewusst noch kein Profil). Die ausführbare Demo nutzt davon getrennt explizit gekennzeichnete synthetische Beispielprofile unter `config/assessment_profiles/{pa1,pa2,ba}.yaml`.

---

## 2. Öffentliche Quellen-Provenienz (Abruf 26.11.2026 UTC)

Alle folgenden Einträge dokumentieren den öffentlichen Abruf vom **26.11.2026 UTC** (lokale Implementierung/Tests: 27.11.2026 Europe/Berlin; unveränderter Inventarabgleich: 28.11.2026). Es wurden ausschließlich öffentliche Hochschulunterlagen geöffnet. Die Archive und extrahierten Originaltexte liegen ausschließlich in ignorierten lokalen Arbeitsverzeichnissen außerhalb der Repository-Auslieferung. Das Original der Projekt-PowerPoint liegt nicht vor.

### 2.1 Übersicht der geprüften öffentlichen Hochschulquellen

| Originalquelle | Tatsächliche Prüfung (26.11.2026 UTC) | Anwendung & Status |
|---|---|---|
| [DS/KI: Projekt- und Bachelorarbeiten](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/data-science-kuenstliche-intelligenz/projekt-und-bachelorarbeiten/) | HTML gelesen, Byteabruf & SHA-256; alle 3 verlinkten ZIP-Pakete öffentlich abgerufen, alle 18 PDF-/Word-Inhalte lokal extrahiert | Höchste fachliche Priorität innerhalb der StuPrO; exakte Bindung `PA1/DS25`, `PA2/DS24`, `BA/DS23` (`CANDIDATE`) |
| [WI-Richtlinien / Box (Palleduhn)](https://app.box.com/s/mcqho6icl8) | Mit Webwerkzeug nicht zugänglich; Dokumentversion und Inhalt nicht bestätigt | **`MANUAL_IMPORT_REQUIRED`** — keine Umgehung, kein erfundener Inhalt, kein Hash |
| [Fakultätsrichtlinie 5.0](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/ressorts/esc/Lehrende/Richtlinien_Version2023-07-18.pdf) | 33 Seiten im Webwerkzeug gelesen (Stand 18.07.2023); direkter Byteabruf fehlgeschlagen (`HTTPError`) | Kandidat, **SHA-256 unbekannt** (kein Hash aus Webtextdarstellung ausgegeben); neuere Fassung & Jahrgangsbindung unbestätigt |
| [Studienverlauf DS/KI](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/studienverlauf-organisatorisches-1/) | Rahmenstudienplan (`26-09-21` / 21.09.2026), Kurzbeschreibung (`2025-04-07` / 07.04.2025) und Modulhandbuch im Webwerkzeug geöffnet | Studienkontext; nicht als aktiver Katalog importiert, keine abgeleiteten Notengewichte |
| [DHBW-Dokumentensammlung](https://www.dhbw.de/die-dhbw/dokumente/) | Seite, StuPrO Wirtschaft 26/2026, allgemeine StuPrO 21/2025 und Vertraulichkeitsblatt Mai 2026 geöffnet | Kohortenspezifische Anwendbarkeit und Übergangsvorschriften vom Prüfungsamt zu bestätigen |
| [KOWISSA Serviceportfolio](https://www.mosbach.dhbw.de/service-einrichtungen/education-support-center/kompetenzzentrum-wissenschaftliches-arbeiten/serviceportfolio/) | Erreichbar; Pflege der Mosbacher Richtlinien und Angebote beschrieben | Ergänzende Orientierung; keine daraus abgeleiteten Bewertungskriterien |

### 2.2 Dokumentierte Top-Level-Quellenstände & SHA-256-Prüfsummen

| Quellen-ID | Original-URL | SHA-256 / Abrufbefund |
|---|---|---|
| `ba-ds23` | [Unterlagen_Bachelorarbeit_DS23.zip](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/wi/bachelorarbeit/Unterlagen_Bachelorarbeit_DS23.zip) | `7463e01ede60309f17b037b443346d088ae7022b32ad5779c564287184f61d2e` |
| `pa2-ds24` | [Unterlagen_Projektarbeit2_DS24.zip](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/ds/Unterlagen_Projektarbeit2_DS24.zip) | `365623e8031412c32320ff59620be163e61e356f4605fcf3adf756483e00ff09` |
| `pa1-ds25` | [Unterlagen_Projektarbeit1_DS25.zip](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/ds/Unterlagen_Projektarbeit1_DS25.zip) | `dd7b73139eaaf876233068c5bdf28e67261d59a691ee71ce84493996d525b532` |
| `ds-work-page` | [projekt-und-bachelorarbeiten/](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/data-science-kuenstliche-intelligenz/projekt-und-bachelorarbeiten/) | `af393b6d2de7a086f76fc984b5b18e0e22fcf711501861525231992531d0a412` |
| `faculty-5-0` | [Richtlinien_Version2023-07-18.pdf](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/ressorts/esc/Lehrende/Richtlinien_Version2023-07-18.pdf) | **`HTTPError`** *(direkter Byteabruf fehlgeschlagen; kein Hash erfunden)* |
| `confidentiality-may-2026` | [Infoblatt_Vertraulichkeit.pdf](https://www.dhbw.de/fileadmin/user_upload/Dokumente/Qualitaetsmanagement/Infoblatt_Vertraulichkeit.pdf) | `7d0128920e3c8e0828b932d4d895c03127f4e8490f3656c3f1951b1cedb11639` |

### 2.3 Vollständiges öffentliches Paketinventar (18 Mitgliedsdateien)

Alle 18 öffentlichen Hochschulvorlagen (keine vertraulichen studentischen Arbeiten) wurden lokal textuell extrahiert. Identische Dateien über mehrere Pakete hinweg bleiben über denselben Hash nachvollziehbar (z. B. `Gutachtenformular_PA-BA_09.01.2023.dotx`, `Aufsetzen einer LateX-Umgebung.pdf`, `DHBW_MOS_Expose.pdf`).

#### Paket `ba-ds23`

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| `BacArbeitenTermineInfos.pdf` | 360672 | `8bf2830653a2f28f70a4d4237e1940557caf4d961882cc2bb099519d20edbc58` |
| `Aufsetzen einer LateX-Umgebung.pdf` | 105831 | `d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0` |
| `Bachelorarbeit_Vergabeformular.pdf` | 490486 | `c67a7496e593f626a0c219cdef2c54e0e199b23035c88bb57f98f4ceb013675a` |
| `DHBW_MOS_Expose.pdf` | 111885 | `9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960` |
| `Gutachtenformular_PA-BA_09.01.2023.dotx` | 67942 | `d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9` |
| `WI_DS-Regeln-Bachelorarbeiten-2026.pdf` | 217162 | `5499288fc52ac73d73af0955d92846062d3e3efbc57998a6331ab52a17b7d533` |

#### Paket `pa2-ds24`

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| `ProjektarbeitenTermineInfos_PA2.pdf` | 297533 | `91c7e5078ece3839fd939c4ce002440620ac2fc5314bd5afe43d9473123e2f52` |
| `Aufsetzen einer LateX-Umgebung.pdf` | 105831 | `d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0` |
| `Projektarbeit_2_Vergabe.docx` | 27891 | `076b8ecba27c27f0b677755610911291e523ae35d3c66cfd49b895d6cf3b4f28` |
| `Projektarbeit_2_Vergabe.pdf` | 33369 | `6adf499510f1ce97b6ba59e5c98d339ec3147d962bb74c69aa9125ccabddf2f2` |
| `DHBW_MOS_Expose.pdf` | 111885 | `9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960` |
| `Gutachtenformular_PA-BA_09.01.2023.dotx` | 67942 | `d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9` |

#### Paket `pa1-ds25`

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| `ProjektarbeitenTermineInfos_PA1.pdf` | 294141 | `5c81233e4a91722fec7736e235c8d6052fb390ab430b29d4a226ba99febea622` |
| `Aufsetzen einer LateX-Umgebung.pdf` | 105831 | `d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0` |
| `Projektarbeit_1_Vergabe.docx` | 28334 | `d676eae340a38f396428febd85b1ebadcafbce447e36b31d8bdbd27747d976c5` |
| `Projektarbeit_1_Vergabe.pdf` | 17437 | `c53ba36638002c109b2508bb14063890ffb2b69727bf25744dff3d8aada3013c` |
| `DHBW_MOS_Expose.pdf` | 111885 | `9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960` |
| `Gutachtenformular_PA-BA_09.01.2023.dotx` | 67942 | `d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9` |

*(Historischer Hinweis: Originalhashes bleiben unverändert erhalten; aktuelle externe Erreichbarkeit wurde bei späteren Dokumentationsabgleichen nicht erneut abgefragt. Die Einträge ersetzen keine institutionelle Freigabe.)*

---

## 3. Dokumentierte Quellenkonflikte (müssen bis zur Klärung sichtbar bleiben)

Priorität in der Quellenhierarchie ersetzt keine menschliche Konfliktentscheidung. Alle vier folgenden Konflikte blockieren eine normative Aktivierung bis zur fachlichen Klärung:

| # | Konfliktbereich | Befund in den öffentlichen Quellen | Verbindlicher Umgang im System |
|---|---|---|---|
| **K1** | **PA1/PA2 Seitenumfang & Abstracts vs. Fakultätsrichtlinie 5.0** | `PA1/DS25` und `PA2/DS24` fordern **20–30 Inhaltsseiten unter Ausschluss** von Abbildungen, Tabellen, Verzeichnissen und Anhängen sowie **verpflichtende DE- und EN-Abstracts (je 100–200 Wörter)**. Die Fakultätsrichtlinie 5.0 schließt Abbildungen/Tabellen dagegen **ein** und beschreibt Abstracts als **optional**. | Konflikt sichtbar ausweisen; keine automatische Vorrangauflösung ohne hash-gebundene Freigabe (`OF-07`). |
| **K2** | **BA/DS23 Seitenumfang & „Stand 2024“ vs. Titel „2026“** | `BacArbeitenTermineInfos.pdf` (S. 2) und `WI_DS-Regeln-Bachelorarbeiten-2026.pdf` (S. 1) nennen **40–60 Seiten**, jedoch sind die Zählweisen beider Dateien und der Fakultätsrichtlinie 5.0 nicht eindeutig identisch; zudem trägt das Regel-PDF im Kopf **„Stand 2024“** bei Titel **„2026“**. | Abstract-Wortgrenzen aus PA1/PA2 werden **nicht** auf BA übertragen; Zählweise und Versionsstand bleiben offen (`OF-07`). |
| **K3** | **Gutachtenformular 2020 vs. 2023 & Palleduhn-Abgrenzung** | Das in allen drei Paketen identische `Gutachtenformular_PA-BA_09.01.2023.dotx` (4 Blöcke 20/40/30/10, Detailkriterien-Gewichte `null`) rechnet mit halben Punkten, während der Katalog-Basisentwurf auf der Fassung **18.11.2020** aufbaut (`OF-12`). Das öffentliche Formular ist **nicht** als das im Professorengespräch genannte Palleduhn-Original bestätigt. | Punkte-/Notenskala wird nur als Fundstelle registriert; automatische Notenberechnung ist gesperrt; Beispiel- oder Formularregeln dürfen niemals als Palleduhn-Original ausgegeben werden. |
| **K4** | **PA2-Jahrgangstippfehler, Moodle & organisatorische Nachweise** | Die PA2-Webseite nennt an einer Stelle `DS23` innerhalb des `DS24`-Abschnitts; Moodle-Verweise sind zugangsbeschränkt; Themenanmeldung und Exposé sind organisatorische Nachweise, die sich nicht zuverlässig aus einem Thesis-PDF ableiten lassen. | Kein Termin-/Kursraumautomatismus; Themenanmeldung, Exposé und Unterschriften bleiben `MANUAL_REVIEW_REQUIRED`. |

---

## 4. Operator-Import, Speichergrenzen & Mess-Guardrails

### 4.1 Offline-Importablauf für autorisierte lokale Operatoren

1. Öffentliche Herkunft, Lizenz und genaue Dokumentversion unabhängig prüfen.
2. Metadaten nach `SourceDocument` bereitstellen (Standardklassifizierung ist `RESTRICTED`, muss begründet auf öffentlich gesetzt werden).
3. Ausschließlich ausdrücklich öffentliche Dateien offline über die CLI importieren:

```powershell
$env:PYTHONPATH='backend'
.venv\Scripts\python.exe -m app.knowledge.cli public-guideline.pdf metadata.yaml `
  --store C:\ApprovedPublicLibrary --curator reviewer-id --public-provenance-reviewed
```

4. Der Import bleibt im Status **`CANDIDATE`**. Unterstützte Formate (`PDF`, `DOCX`, `DOTX`, `XLSX`, `Markdown`, `HTML`, `YAML`, `JSON`) werden begrenzt lokal extrahiert — ohne Makro- oder Formelauswertung, ohne externe Ressourcen, ohne OCR, ohne Anspruch auf visuelle Vollständigkeit oder zuverlässige Seitengeometrie.
5. Kriterien und Zahlen manuell mit den Originalfundstellen abgleichen. Das Palleduhn-Original darf erst nach tatsächlicher Bereitstellung identifiziert werden.
6. Gültigkeit, Jahrgang, StuPrO und Konflikte durch zuständige Personen bestätigen. Separate **`HumanApproval`**-Belege binden Reviewer, Zeitpunkt und vollständigen Inhaltshash.

### 4.2 Harte Speicher-, Server- und Messgrenzen

- **Kein HTTP-Import / keine Repo-Approvals im Entwicklungsserver:** Der Entwicklungsserver bietet **keinen** HTTP-Endpunkt für Import oder Freigabe und lädt keine Approval-Dateien aus dem Repository. Eine CLI-Parameterangabe ist kein Hochschul-SSO-Rollennachweis und autorisiert keine vertraulichen Importe.
- **Ablage außerhalb des Repositorys (`KnowledgeStore`):** Originalhash, Extraktion und Metadaten liegen in einer privaten Verzeichnisstruktur außerhalb des Git-Repositorys (geschützt durch exklusive Dateierstellung sowie Symlink-, Traversal- und ZIP-Expansionsprüfungen). Geprüfte öffentliche Bibliotheksbestände haben einen eigenen Lebenszyklus getrennt von flüchtigen Begutachtungsdaten; private Bibliotheken und analyseübergreifende RAG-Indizes sind nicht freigegeben.
- **Kriterieninterpretationen (`AcademicContext`):** Versionierte PUBLIC-Kontexte unter `config/institutions/dhbw/mosbach/academic_context/` werden paarweise als `context-<sha256>.json` + `approval-<sha256>.json` abgelegt (max. 200.000 Bytes; Freigabe erfordert serverseitige Berechtigung `approve_rubric`, welche die Demo-Identität `synthetic-demo` nicht besitzt). Studentische Arbeiten dürfen dort niemals gespeichert werden (Details in [architektur_und_vertraege.md](architektur_und_vertraege.md)).
- **Mess-Guardrails für formale Prüfungen:** `PASS`/`FAIL` entsteht nur bei aktiver Regel und zuverlässigem Messwert. Seitenumfangsprüfungen erfordern eine geprüfte, dokumenthashgebundene Inhaltssegmentierung — **die rohe Gesamtseitenzahl eines PDFs wird niemals als Inhaltsumfang ausgegeben**. Die Abstractzählung berücksichtigt nur explizit abgegrenzte Textblöcke (unsichere Seitenumbrüche zählen nicht als vollständiges Abstract). Unklare Grenzen, Layout, Unterschriften und organisatorische Nachweise bleiben stets `MANUAL_REVIEW_REQUIRED`.

---

## 5. DHBW-Kriterienkatalog (4 Blöcke · 18 Kriterien · 126 Fragen)

Einzige maschinenlesbare Quelle für Kriterien, unveränderliche Frage-IDs, Typzuordnungen (`PA1`/`PA2`/`BA`), Parameter und Regelentwürfe ist [thesishounds_kriterienkatalog.yaml](../Prüffragen/thesishounds_kriterienkatalog.yaml) (aktuell Version `0.3.1-entwurf`, Stand 18.12.2026). Dieses Dokument führt bewusst keine zweite Kopie der 126 Einzeltexte.

### 5.1 Struktur, Methodenverteilung & Regelzuordnung

| Block | Max. P. | Kriterien (ID & Kurzname) | Fragen | REGEL | KI+REGEL | KI | MENSCH | Besonderheit / Regeltyp |
|---|---:|---|---:|---:|---:|---:|---:|---|
| **1 · Themenerfassung und Strukturierung** | **20** | `1.1` Problemstellung & Zielsetzung (8) · `1.2` Erfassung des Themas (7) · `1.3` Gliederung (8) · `1.4` Aktualität & Praxisrelevanz (6) | **29** | 3 | 3 | 22 | 1 | Alle `standard` (bester Pilotblock) |
| **2 · Themenbearbeitung** | **40** | `2.1` Begriffe & Terminologie (7) · `2.2` Untersuchungsmethodik (7) · `2.3` Schlüssige Umsetzung & Argumentation (8) · `2.4` Analyse vorgefundener Lösungsmuster (8) · **`2.5` Eigenständige Ansätze (7)** · `2.6` Kritische Reflexion & Ausblick (7) | **44** | 0 | 1 | 36 | 7 | **`2.5` komplett `nur_befunde` (strikt menschliche Bewertung)** |
| **3 · Quellenauswahl und Quellenauswertung** | **30** | `3.1` Wissenschaftliche Quellen (7) · `3.2` Praxisnahe Informationen (7) · `3.3` Kritische Distanz (7) | **21** | 2 | 6 | 11 | 2 | Alle `standard` |
| **4 · Formale Aspekte** | **10** | `4.1` Äußere Form (7) · `4.2` Verzeichnisse (7) · `4.3` Sprache & Stil (5) · **`4.4` Umfang (5)** · `4.5` Zitiertechnik (8) | **32** | 15 | 9 | 5 | 3 | **`4.4` eigene Umfangsregel** (Toleranz + `4.4-M1`); `4.5-M1` externes Plagiats-Tool |
| **Gesamt** | **100** | **18 Kriterien (unveränderliche IDs `1.1`–`4.5`)** | **126** | **20** | **19** | **74** | **13** | `PA1`/`PA2`/`BA`-Steuerung über `V`-Präfix im YAML |

**Die 13 unveränderlichen `MENSCH`-Fragen (Gutachter-Checkliste, keine KI-Antworten):**

- Block 1: `1.2-M1` (fachlich richtige Themenerfassung / Aufgabenstellung)
- Block 2: `2.1-M1` (fachliche Korrektheit der Terminologie), `2.2-M1` (fachliche Methodeneignung), `2.3-M1` (logische Schlüssigkeit), `2.4-M1` (fachlich zutreffende Bewertung der Lösungsmuster), `2.5-M1` (tatsächliche Eigenständigkeit), `2.5-M2` (fachliche Tragfähigkeit & Umsetzbarkeit), `2.6-M1` (fachliche Plausibilität des Ausblicks)
- Block 3: `3.1-M1` (fehlende maßgebliche Standardwerke), `3.3-M1` (inhaltlich korrekte Quellenwiedergabe)
- Block 4: `4.1-M1` (unterschriebene Selbstständigkeitserklärung), `4.4-M1` (Betreuer-Zustimmung zur Umfangsabweichung), `4.5-M1` (Plagiatsverdacht über Hochschul-Tool, `OF-13`)

### 5.2 Aktueller IST-Status, Antwortvertrag & Validierung

- **IST-Disposition (`ScientificCatalog`):** Alle 126 unveränderlichen IDs sind im Code verankert (`backend/app/assessments/catalog.py` prüft hart `4 / 18 / 126` sowie `{REGEL: 20, KI+REGEL: 19, KI: 74, MENSCH: 13}`; `4.3-E2` wurde nach W3 von KI zu KI+REGEL). Ohne Schicht-1-Lauf werden **13 Fragen als `HUMAN_REQUIRED`** und **113 Fragen als `BLOCKED_APPROVAL`** geführt (`automatische_aggregation_aktiv: false`).
- **Schicht-1-Executor (Entwurf, `ENABLE_S1_EXECUTOR`, Default aus):** Beantwortet die 113 automatisierbaren Fragen im unabhängigen KI-Lauf: zunächst extrahiert Phase 2.3 (`s1_research_core.py`) einmal zentral `research_core` (Problem, Ziel, Haupt-/Teilfragen, Abgrenzung) aus Einleitung und Front-Matter-Abstract (Fallback: erste Seiten) mit sofortiger Python-Offset-Prüfung via `find_quote` und ehrlicher `MODEL_INTERPRETATION`-Provenienz; danach laufen 38 REGEL-/KI+REGEL-Handler (inkl. `pypdf`-Layout-Handler für `4.1-K3`, `4.1-E1`, `4.1-E2`, `4.2-K2` bei vorhandenen PDF-Metriken — ohne PDF-Layoutdaten weiterhin ehrlich `LAYOUT_DATA_UNAVAILABLE` — sowie deterministischer Vorprüfung für `4.1-E3` und `3.3-K1`) und die KI-Fragen gebündelt je Kriterium mit dynamischem Kontextbudget gegen `model.context_length`, aufgelösten `{parameter}`-Werten und reproduzierbarer Absatz-Stichprobe. Die 13 `MENSCH`-Fragen werden nie von der KI beantwortet oder vorgeprüft und stehen vor Freigabe als statische Checkliste im Cockpit (`/human-questions`) bereit. Die Gutachter:in kann sie in der Erstbewertung optional beantworten (`question_answers`, nur `MENSCH`-IDs) und je DHBW-Kriterium eine eigene Tendenz oder „nicht relevant“ setzen (`catalog_criteria`, G5 nur bei `2.4`/`3.2`). Erst nach Freigabe wirken G5 und `4.4-M1` (Zustimmung) in `human_adjusted_rule`; das unabhängige Schicht-1-Ergebnis bleibt unverändert. Hilfen nach Freigabe (`/human-aids`, 0 Modellaufrufe) sind reine Hinweise und keine Antworten. Coverage je Frage: `REVIEWED`, `NOT_RUN` (Modellaufruf gescheitert oder Budget erschöpft, `MODEL_UNAVAILABLE`/`BUDGET_EXHAUSTED`) oder `HUMAN_REQUIRED`. `NOT_FULFILLED` ist nur mit gefundenem Beleg oder vollständiger Messung, Suchbereich, Grund und Regelversion möglich; ein erfolgloser Suchlauf bleibt `UNCLEAR`, Extraktionsverlust `NOT_VERIFIABLE`. Ergebnisse bleiben ohne Punkte und ohne Note.
- **Prüfaspekte (`pruefaspekt`):** Je Frage fachlich zugeordnet (52 `EXISTENCE`, 44 `QUALITY`, 30 `CONSISTENCY`); Konsistenzfragen wie `1.1-E2`, `1.2-K3`, `1.2-E2`, `2.3-K1` tragen `CONSISTENCY`.
- **Sprachprüfung 4.3 (`LocalLanguageTool`, hinter Feature-Flag, nur `PUBLIC`):** `check_pages` wertet für `4.3-K1` / `4.3-E1` ausschließlich Rechtschreib-, Grammatik- und Zeichensetzungskategorien (`TYPOS`, `GRAMMAR`, `PUNCTUATION`, `CASING`, `COMPOUNDING`, `CONFUSED_WORDS`) aus und überspringt Zitate, Inline-Code und Formeln; Stil- und Typografie-Regeln werden nicht gezählt. Der nachgelagerte KI-Filter (`GatewayTermFilter`) darf nur Fachbegriffe, Eigennamen und Code-Bezeichner bis max. `max_anteil_fachbegriffe = 0,3` streichen; Python rechnet die Quote und den K.o.-Auslöser (`> 3 × fehler_je_seite_grenze`). **Kalibrierungshinweis (`OF-11`/`OF-14`):** `fehler_je_seite_grenze = 1.0` ist ein unverbindlicher Entwurfswert (`status: vorschlag`) und muss im Pilot an menschlich bewerteten Arbeiten kalibriert werden. Teilprüfungen (`complete: false`) bleiben ehrlich `UNCLEAR` mit dokumentiertem Stichprobenumfang.
- **Übersicht bedingt `NOT_VERIFIABLE`-Fragen (M3-Liefernachweis):**

| Fragen / Bereich | `NotVerifiableReason` | Auslöser & Abgrenzung |
|---|---|---|
| `3.1-K1` | `OPEN_PARAMETER` | `min_anzahl_wiss_quellen` ist offen (`OF-06`, Werte `null`). |
| `4.1-K3`, `4.1-E1`, `4.1-E2`, `4.2-K2` (+ `bildrahmen`) | `LAYOUT_DATA_UNAVAILABLE` | Fehlen lokale PDF-Layoutmetriken (`pypdf-layout.v1`, z. B. reine Text-Fixtures/Scans), bleiben Layoutfragen ehrlich nicht prüfbar (`W6`). |
| `4.3-K1`, `4.3-E1` | `SERVICE_DISABLED` | Lokales LanguageTool deaktiviert, nicht erreichbar oder Dokument nicht `PUBLIC`. |
| Fragen mit Suchbereich `anhang` (z. B. `4.4-E1`) | `LOCKED_APPENDIX` | Dokument trägt Extraktionswarnung `LOCKED_APPENDIX`. |
| Alle 113 automatisierbaren Fragen | `EXTRACTION_UNRELIABLE` / `CONTEXT_INCOMPLETE` | Blockierende Extraktionswarnung → 0 Modell-/LanguageTool-Aufrufe. |
| Einzelne KI-Fragen bei Ausfall, Budgetende oder zu kleinem Modellfenster ohne Platz für Dokumenttext | `MODEL_UNAVAILABLE` / `BUDGET_EXHAUSTED` | Zählt in Coverage als `NOT_RUN`, niemals als geprüft oder `nein`. |

*(Hinweis zu Zitier-Presets: `neutral` [Durchgängigkeit] und `palleduhn_2026` [`[Autor (Jahr), S. x]` ohne Fußnoten] laufen rein in Python über `s1_subchecks.py`, `s1_doc_handlers.py` und `citation_mentions.py`, unabhängig von der optionalen Node/`citeproc-js`-Bridge `citation_style.py`.)*
- **7-Stufen-Antwortvertrag & Dimensionen:** Jede automatisierte Katalogfrage nutzt die sieben Zustände `FULFILLED`, `PARTIAL`, `NOT_FULFILLED`, `CONTRADICTORY`, `UNCLEAR`, `NOT_APPLICABLE`, `NOT_VERIFIABLE` sowie eine der drei Dimensionen `EXISTENCE`, `QUALITY`, `CONSISTENCY` (Details in [gesamtkonzept.md](gesamtkonzept.md)). Historische `legacy_antworten` dürfen nicht still in alte Ja/Nein-Aggregationen eingehen; im YAML enthaltene Tendenzen, Gewichte, Schwellenwerte, K.o.-Auslöser und Punkteumrechnungen sind deaktivierte Entwürfe und erzeugen keine KI-Note.
- **Validierungs-CLI ([validate_katalog.py](../Prüffragen/validate_katalog.py)):** Prüft die YAML-Struktur und führt — ausschließlich bei tatsächlich lokal vorliegendem Original-PDF — einen Abgleich gegen den DHBW-Gutachtenbogen aus:

```powershell
python Prüffragen/validate_katalog.py Prüffragen/thesishounds_kriterienkatalog.yaml <Original-Gutachtenbogen.pdf>
```

Ohne das Original-PDF wird kein erfolgreicher Bogenabgleich behauptet. Automatisierte Vertragstests (`tests/unit/test_institutional_rules.py`, `tests/security/test_academic_privacy.py`, `CAT-01` / `CAT-02`) sichern Identität, Frageanzahl, Methodenverteilung, Arbeitstypen und Sperrzustände ab (siehe [status_und_validierung.md](status_und_validierung.md)).

### 5.3 Palleduhn-2026-Overlay (`SCRUM-20` / `SCRUM-32`, Status `vorschlag`)

Die Inhalte aus `SCRUM-20` sind in eigener Formulierung (ohne Originaltext) im Katalog hinterlegt; Werte und Regeln brauchen weiterhin die fachliche Freigabe:

- **Deckblatt (`deckblatt_pflichtangaben`, Kap. 7.1.3):** 14 Felder (DHBW-Name, Art der Arbeit, Titel, Verfasser\*in, Studiengang, Bearbeitungszeitraum, Kurs, Studiengangsleitung, wissenschaftliche Betreuung mit E-Mail, Unternehmen mit Adresse, Unternehmensbetreuung mit E-Mail), `Sperrvermerk` optional; die Matrikelnummer ist verboten und wird nur als eigene Teilprüfung gemeldet.
- **Quellen-Negativliste (`quellen_negativliste`, Kap. 9.2):** Wikipedia, Skripte, Trivialliteratur, Schulungsunterlagen. Trivialliteratur ist per Regel nicht erkennbar: Monographien gehen mit in den Klassifikationsaufruf, das Modell darf sie nur zusätzlich als `NEGATIVLISTE` markieren; der Gutachter entscheidet.
- **Deltas `D01`–`D15`** mit Kapitelverweisen für die Kriterien `1.1`, `1.3`, `2.2`, `2.6`, `3.1`, `4.1`, `4.2`, `4.3`, `4.4` und `4.5` in den Kategorien `!` (Pflicht), `?` (Preset) und `Stil` (u. a. `D10`: Ich/Wir-Verbot für `4.3-E2`, Kap. 8.1.2, ausgenommen wörtliche Zitate, Erklärungen, Vorwort und Anhänge; `D15`: Stilhinweis auf `4.3-E3` mit Modul `s1.palleduhn_stil`, Relevanz `LOW` und Ausschluss aus der Standardregel).
- **„?“-Optionen (`presets.fragezeichen_optionen`, vollständig 9):** Richtlinienbasis (reine Dokumentationsoption), Zitierstil (`[Autor (Jahr), S. x]` ohne Fußnoten), Quellengruppierung, Anführungszeichen, Datumsformat, Abkürzungsverzeichnis, Bildrahmen (Anker `4.1-E1`, `pypdf`-Vektorrahmen-Heuristik), Forschungsfrage in der PA, Gender-Hinweis. Presets: `neutral` (Default), `palleduhn_2026` (alle `STRENG`), `individuell` (Gutachter entscheidet); Auswahl im Wizard beim Anlegen des Falls. Preset-Befunde sind immer `LOW` und zählen nicht in der Standardregel. Ergänzend laufen hinweisende Sub-Checks auf akademische Titel und Dubletten im Literaturverzeichnis (`4.2-E4`), Abstract-Sprache/-Länge (`4.1-K2`) und Palleduhn-Stilhinweise (`4.3-E3`, `LOW`).
- **Harte Compliance-Grenze (`SCRUM-32`):** Das Original-PDF der Palleduhn-Richtlinie wird niemals im Git-Repository gespeichert und nicht per Volltext-RAG indiziert. `validate_katalog.py` (S26) prüft Deckblattfelder auf Dubletten, erlaubt `wert: null` nur bei Status `offen` und prüft jede `frage_id` der Preset-Optionen.

Sämtliche offenen Katalog- und Palleduhn-Entscheidungen (**`OF-01` bis `OF-14`**, **`E1` bis `E6`**, **`SCRUM-20`/`32`**) sowie die zugehörigen Stakeholder-Freigaben sind zentral in [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md) dokumentiert.

---

## 6. Weiterführende kanonische Dokumente

- Gesamtkonzept v1.3 (SOLL, G1–G12, IST-vs.-SOLL-Abgleich): [gesamtkonzept.md](gesamtkonzept.md) · [gesamtkonzept_workflow.html](gesamtkonzept_workflow.html)
- Technische Verträge, `AcademicContext` & Katalog-Integration: [architektur_und_vertraege.md](architektur_und_vertraege.md)
- Alle offenen Fragen (`OF-01..14`, `E1..E6`), ADRs & Freigabe-Blocker: [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md)
- IST-Status, Validierung & Traceability (`CAT-01`/`CAT-02`): [status_und_validierung.md](status_und_validierung.md)
- Datenschutz, Sperrvermerk & Quellenklassifikation: [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)
- Master-Index: [README.md](README.md)
