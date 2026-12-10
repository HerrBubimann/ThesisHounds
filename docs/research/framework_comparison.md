# Technische Entscheidungsmatrix

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die aktuelle Verbesserung betrifft lokale Kriterien-/Formular-/Labverträge. Keine neue Frameworkdependency, keine Modellaktivierung und kein zusätzlicher Datenfluss wurden dafür eingeführt.
<!-- /documentation-review -->

Stand: 10.12.2026. Statische Originalquellenprüfung, **keine Installations-/Inferenztests**
der Fremdframeworks. [Metadaten und Root-Datei-Blobs](framework_source_manifest.json)
dokumentieren den geprüften öffentlichen Repositoryzustand; Branches sind veränderlich.
Jede tatsächliche Übernahme benötigt zusätzlich gepinnte vollständige Source-/Dependency-
und Lizenzprüfung. Letzter Push ist ein Aktivitätsindikator, keine Wartungsgarantie.
Aufwand S/M/L ist eine projektspezifische Schätzung, kein gemessener Integrationsaufwand.

| Kandidat / Originalquelle | Nutzen / Überschneidung | Lizenz / beobachtete Aktivität | Lokalität / Ressourcen / Evidenz | Entscheidung und Aufwand |
|---|---|---|---|---|
| [Agentic Paper Review](https://github.com/ngstcf/agentic-paper-review), [UNU-Guide](https://c3.unu.edu/projects/ai/paperreview/userguide.html) | konfigurierbare Kriterien, Specialist/Editor/Judge, Promptdateien; vorhandene ThesisHounds-Rollen/Gateway decken viel ab | MIT, Push 29.10.2026; requirements u.a. LiteLLM, Docling≥2.143, Transformers≥5.16; kein Integrations-Locknachweis | lokaler OpenAI-kompatibler Pfad möglich; Literatur-/Faktenpfade und Cloudmodelle optional; Docling benötigt zusätzliche Modelle; kein Deutscharbeiten-Benchmark | **Referenz, kein neuer Workflowkern**. Rollen-/Promptkonfiguration als Muster; bestehenden Human-First-Gate beibehalten. TLS-Problem im Wrapper verhindert ungeprüfte Übernahme. S für Muster, L für Vollintegration |
| [ReviewGrounder](https://github.com/EigenTom/ReviewGrounder) | Draft → Literatur/Resultate/Insights → Refiner; paper-spezifische ReviewBench-Rubriken; ergänzt Qualitätsgate konzeptionell | kein LICENSE im geprüften Rootmanifest, GitHub keine erkannte Lizenz; Push 10.05.2026. Keine angenommene Nutzungserlaubnis | OpenAI-kompatible lokale vLLM-Konfiguration, aber externe Asta-/Semantic-Scholar-Recherche, Reranker; 14B+120B-Versuch ressourcenintensiv; Paper-/Judgeabhängigkeit | **Methodische Referenz**, unabhängige Richtigkeits-/Relevanz-/Neuheitslabels ergänzen. Kein Code/Datensatz importiert. Lizenz/Referenzvalidierung blockiert; M/L |
| [AutoRubric](https://github.com/delip/autorubric) | Few-Shot-Konfiguration, atomare Kriterien, mehrere Judges, Abstention, Kalibrierung, Metriken; überschneidet bestehendes Lab | LICENSE und pyproject explizit MIT trotz GitHub NOASSERTION; Push 06.12.2026; Python≥3.11, LiteLLM, diskcache, SciPy, sklearn, statsmodels, krippendorff, weitere Provider | lokale Backends prinzipiell, aber Provider-/Cachepfade müssen separat geprüft werden; validierte Aufgabenkontexte unterscheiden sich von Thesen | **Verfahrensadaption ohne Dependency**: explizite qualitative Anker, eingefrorene Splits, getrennte Methodikbedingungen, Mehrgutachter-/Komplementaritätsverträge. Keine Auto-Gewichte/Noten. M |
| [MARG](https://github.com/allenai/marg-reviewer) | spezialisierte Gruppen und Langdokumentverteilung als Referenz zu fest/adaptiv/blind | Apache-2.0; Push 05.03.2026; Docker/GPT-Cache und OpenAI-Setup im Original | Standardpfad externes GPT, optionale AWS-SES-Nachricht; erheblicher Tokenaufwand; Nutzerstudie n=9 | **Vergleichsarchitektur**, keine Ablösung vorhandener Agenten und kein E-Mail-/Cloudpfad. Nutzen nur mit gleichen Dokumenten/Budgets prüfen. M/L |
| [OpenReviewer](https://github.com/maxidl/openreviewer), [Modellkarte](https://huggingface.co/maxidl/Llama-OpenReviewer-8B) | spezialisierter Reviewvergleich; Generalmodelle bleiben bestehende Baselines | Modell `llama3.1`, getrennt von unklarer Repository-Code-Lizenz; Push 21.06.2025; NAACL-2025-Demonstration | englische ML-/AI-Daten, Markdownreview; strukturierter ThesisHounds-JSON-Vertrag nicht belegt; 8B-Gewichte ca. 16,1 GB plus KV-/Runtimebedarf | **Nicht aktiviert**; [Artefaktprüfung](../security/external_framework_review.md#openreviewer-artefakte). Freigabe, vollständige lokale Hashprüfung, Hardware-/Deutschbenchmark fehlen. L/P2 |
| [OSA.Edu](https://github.com/ITMO-NSS-team/OSA.Edu) | Literature Verification, Document Map, Repositoryqualität und Report-Code-Prüfung | BSD-3-Clause; Push 08.12.2026; FastAPI/React und Host-LLM-/APIadapter | Originalsetup OpenRouter, optionale angemeldete Host-CLI, Literaturweb, externes Norm-Control-MCP; Repository-URLs und Joblogs | **Nur Referenz** für konservative Quellenstatus und lokale Artefaktbelege; vorhandene Quellen-/Strukturpfade beibehalten. Kein Repositoryzugriff/Codeausführen integriert. L/P2 |
| [VeritaScribe](https://github.com/legout/veritascribe) | Sprach-/Plausibilitäts-/Zitierprüfung und Annotation; bestehende lokale Prüfer überschneiden | MIT; Push 08.08.2025; Python≥3.13 kollidiert mit Projekt Python 3.12; DSPy, PyMuPDF und mehrere LLM-SDKs | Deutschunterstützung laut README, keine hier nachgewiesene unabhängige Deutsch-Thesisstudie; OpenAI als Default | **Referenz**, keine neuen Dependencies; bestehende LanguageTool-/Zitier-/Konsistenzpfade. M/L |
| [Thesis Review](https://github.com/izzulnorzamani-m4ch/thesis-review) | Kapitelprompts, Anspruchsniveau und fachlich faire Argumentprüfung | CC BY-NC 4.0, README verlangt gesonderte Klärung u.a. für institutionelle kommerzielle Nutzung; Push 18.10.2026 | Claude-Skill statt lokaler sicherer Serverworkflow; keine unabhängige Wirksamkeitsstudie gefunden | **Keine Skill-/Textübernahme**. Nur konzeptioneller Vergleich; eigene sichere Promptverträge. S |
| [Docling](https://github.com/docling-project/docling) | Layout/Tabellen/Formeln/OCR/Lesereihenfolge und strukturierte Provenienz als Parserkandidat | MIT für Code; Modellgewichte und transitive Lizenzen gesondert prüfen | lokale/offline Verarbeitung möglich nach separater Artefaktprovisionierung; Paket hier **nicht installiert** | **Optionaler Kandidat**, kein verpflichtender Zweitparser. Bestehender geprüfter PDF-Pfad bleibt vorläufig primär, weil reale Vergleichsmessungen fehlen. M/P2 |

## Konkrete Übernahmen

Übernommen wurden **Methoden**, kein Fremdcode: arbeitsunabhängiges Kriterienverständnis,
versionierte freigegebene Erwartungen, kontrollierte Anker-/Splitverträge sowie getrennte
Qualitätsdimensionen für zusätzliche Befunde. Sie verwenden ausschließlich vorhandene
Registry-, Gateway-, Workflow-, Evidence- und Evaluation-Lab-Schnittstellen.

Nicht übernommen: fremde Orchestratoren, automatische Judge-Entscheidung über die Endnote,
externe Literatursuche aus Abschlussarbeiten, Clouddefaults, Download-/Telemetriepfade,
studentische Codeausführung, fremde caches oder nicht lizenzierte Datensätze.
Eine vollständige Ablösung hätte Gate-/Rechte-/Evidenz-/Frontendmigration erfordert;
ein geringerer Aufwand oder höherer fachlicher Nutzen ist nicht nachgewiesen.

## Docling-Vergleichsprotokoll, noch nicht ausgeführt

Identische synthetische PDFs für beide Parser: zweispaltiger Text, Tabelle mit verbundenen
Zellen, Abbildung mit Beschriftung, Formel, gedrehte Seite und gescannte Seite.
Referenzen werden vorab manuell am Original-PDF markiert. Zu messen sind normalisierte
Texttreue, Kapitel-/Tabellen-/Formelstruktur, Lesereihenfolge, Seiten-/Positionsgenauigkeit,
OCR-Abdeckung, Walltime und Peak-RAM; zusätzlich Offlinebetrieb und Parsergrenzen prüfen.
Originalbytes/Hash/Seitenreferenzen bleiben erhalten. OCR oder unterschiedliche Lesereihenfolge
darf keine falschen Originalzitate erzeugen. Ohne kontrolliert provisionierte Parsermodelle
und tatsächlich gemessene Resultate bleibt die Parserwahl vorläufig; keine Qualitätsrangfolge.
