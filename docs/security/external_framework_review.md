# Sicherheitsprüfung externer Forschungsframeworks

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die jetzigen Änderungen benötigen keine Fremdframeworkintegration. Die ursprüngliche selektive Prüfung bleibt ausdrücklich keine vollständige transitive Egress- oder Telemetrieabnahme.
<!-- /documentation-review -->

10.12.2026; statische Prüfung ausgewählter Originaldateien. Keine Frameworkinstallation,
keine Ausführung fremden Codes, kein Upload studentischer Arbeiten, keine Modellaktivierung.
Dies ist **keine vollständige transitive Egress-/Telemetrieabnahme**. Der Status für den
produktiven Import aller Kandidaten bleibt `BLOCKED_BY_EXTERNAL_REQUIREMENTS`.
Öffentliche Recherchen dieser Arbeit enthielten ausschließlich veröffentlichte URLs/Titel.

| Originaldatei | Beobachteter Datenfluss / Befund | Konsequenz für ThesisHounds |
|---|---|---|
| [Agentic core/llm_wrapper.py](https://github.com/ngstcf/agentic-paper-review/blob/main/core/llm_wrapper.py) | LiteLLM/requests, providerkonfigurierbare Inhalte; `litellm.verify_ssl = False`, unterdrückte TLS-Warnungen; custom-endpoint HTTP-POST | Wrapper nicht übernehmen. Vorhandenes gepinntes Gateway, TLS-/Endpoint-/Modelldigestprüfung und keine externen Fallbacks beibehalten |
| [Agentic core/literature_searcher.py](https://github.com/ngstcf/agentic-paper-review/blob/main/core/literature_searcher.py) | Requests Session an Semantic Scholar, Suchbegriffe/Paper-IDs; [arxiv_searcher.py](https://github.com/ngstcf/agentic-paper-review/blob/main/core/arxiv_searcher.py) als weiterer Originalpfad im Tree, nicht vollständig auditiert | dokumentabgeleitete Suche bleibt gesperrt; nur vorhandene lokale freigegebene Metadaten |
| [Agentic core/paper_ingestor.py](https://github.com/ngstcf/agentic-paper-review/blob/main/core/paper_ingestor.py) | lokaler Docling-Konverter, OCR-Fallback, Konvertercache; mögliche Modellprovisionierung und transitive Flüsse nicht vollständig geprüft | kein Direktimport in Dokumentzone; separate Offlineartefakte und Worker-/Egressabnahme erforderlich |
| [ReviewGrounder shared/configs/config.yaml](https://github.com/EigenTom/ReviewGrounder/blob/main/shared/configs/config.yaml) | Asta MCP-Endpunkt, Semantic-Scholar-Schlüssel, HF-Reranker und optionaler Reranker-APIpool; Ausgabeablage aktiviert | Literatursucher nicht übernehmen; keine vertraulichen Queries, Titel oder Abstrakte an Asta/S2 |
| [ReviewGrounder llm_service_config.yaml](https://github.com/EigenTom/ReviewGrounder/blob/main/shared/configs/llm_service_config.yaml) | lokale vLLM-Endpunkte konfiguriert; hohe Parallelitäts-/Tokenwerte, keine ThesisHounds-Zugriffsbinding | lokale URL allein genügt nicht: vorhandene Ressourcenlimits, Rollen-/Dokumentscope und Netzwerkpolicy gelten weiter |
| [AutoRubric pyproject.toml](https://github.com/delip/autorubric/blob/main/pyproject.toml), [llm.py](https://github.com/delip/autorubric/blob/main/src/autorubric/llm.py) | LiteLLM/HTTP-Provider, diskcache; ausgewählte Dependencies geprüft, nicht alle Laufzeitpfade auditiert | keine Dependency installiert; nur lokale Verfahrensadaption. Kein Cache mit echten Gutachten in Repo/CI |
| [MARG README](https://github.com/allenai/marg-reviewer) | OpenAI-Schlüssel für Originalworkflow, optional AWS SES, geteilter GPT-Cache für Reproduktion | Originalpipeline, Mailversand und Cache nicht integrieren |
| [OSA .env.example](https://github.com/ITMO-NSS-team/OSA.Edu/blob/main/.env.example) | OpenRouter/API, angemeldete Host-CLI bzw. Bridge, Literaturweb aktiviert, externes MCP-Norm-Control, längere Job-/Logablage | kein Adapterimport; keine Unternehmensrepo-URL, keine Host-CLI/Bridge, kein externes Norm-Control |
| [VeritaScribe pyproject.toml](https://github.com/legout/veritascribe/blob/main/pyproject.toml), [README](https://github.com/legout/veritascribe) | DSPy und Cloudanbieter, OpenAI-Default, lokale custom URL optional; Ergebnis-/Promptoptimierungsartefakte | bestehende lokalen Prüfer nutzen; keine fremden SDK-/Optimierungsflüsse |
| [Thesis Review README/LICENSE](https://github.com/izzulnorzamani-m4ch/thesis-review) | Nutzung im externen Assistant; keine eigene lokale Rechte-/Embargoarchitektur belegt | keine automatische Installation oder Dokumentweitergabe; Lizenz separat |

## OpenReviewer-Artefakte

Original: [Modelldateien](https://huggingface.co/maxidl/Llama-OpenReviewer-8B/tree/main),
[sichtbarer Commit](https://huggingface.co/maxidl/Llama-OpenReviewer-8B/commit/0992ccb4629fe2a6547511983ef1d9e15bb8bd7a).
Beobachtete Revision: `0992ccb4629fe2a6547511983ef1d9e15bb8bd7a`.
Die Webansicht ist kein lokal überprüftes Artefaktmanifest.

Modellkarte: Llama-3.1-basiertes englisches 8B-Modell, Modelllizenz `llama3.1`.
Sichtbar sind vier Safetensors-Shards, Index, config/generation config, Tokenizer,
special tokens und training metadata. Rund 16,1 GB Gewichte bedeuten **nicht** 16,1 GB
ausreichenden VRAM: KV-Cache/Serving-/Kontextoverhead kommen hinzu.
Hardwarewerte für diesen Host sind nicht gemessen. Keine Modellbytes heruntergeladen.
Zugang/ggf. Lizenzannahme des Betreiberkontos wurde nicht getestet.

`training_args.bin` ist ein Pickle-Artefakt und gehört nicht in eine inference-only
Safetensors-Allowlist. Es wird nicht geladen. Für Zulassung fehlen verifizierte SHA-256
**aller** benötigten Dateien, Tokenizer-/Templatebindung, Lizenz-/Herkunfts-/Sicherheitsfreigabe
und Hostmessung. Öffentlich angezeigte Hashes wären nur Sollwerte, keine lokale Prüfung.

vLLM-Nutzung ist als Hub-Anleitung sichtbar, aber nicht mit ThesisHounds-Schema geprüft.
Das Modellbeispiel erzeugt Markdownreviews einschließlich Konferenzbewertungen;
strukturierte JSON-Konformität ist offen. Ollama benötigt separat geprüfte Konvertierung,
GGUF, Tokenizer und Template; keine offiziell verifizierte GGUF-Version gefunden/geprüft.
Die Modellkarte belegt weder deutsche Fachqualität noch sichere Abwehr von Injektionen.
Keine Registryänderung, kein Download, keine Aktivierung und kein externer Inferenzaufruf.

## Daten- und Lizenzgrenzen

ReviewGrounders Rootmanifest enthält kein LICENSE; die angefragte ReviewBench-Datasetseite
war nicht verfügbar. Code-, Review-, Paper- und Datasetrechte sind getrennt zu klären.
Keine automatische Übernahme von ReviewBench oder Trainingsreviews.
AutoRubrics LICENSE wurde trotz GitHub `NOASSERTION` als MIT gelesen;
Thesis Reviews CC-BY-NC-Bedingungen erlauben keine pauschale Integrationsfreigabe.

Ein späterer lokaler Repositorychecker darf nur explizit autorisierte lokale Artefakte
statisch lesen, innerhalb eines bestätigten Pfads ohne Reparse-/Symlinkausbruch.
Keine automatische Klonoperation, Abhängigkeitsinstallation, Tests oder Ausführung
studentischen Codes. Dieser Checker wurde in dieser Änderung bewusst nicht implementiert.

Die neuen AcademicContext-Dateien enthalten ausschließlich PUBLIC-Operatorkonfiguration,
keine Arbeit und kein Gutachten. Freigaberecht `approve_rubric` ist von Bewertungsrechten
getrennt; Demo-/Modell-/Dokumentinhalte können es nicht vergeben. Hashbindung verhindert
unbemerkte Änderungen innerhalb der Anwendung, ersetzt aber keine signierte Ablage/SSO.
Alle vorhandenen Produktions-, Sperrvermerk-, Human-First- und Egresssperren bleiben aktiv.
