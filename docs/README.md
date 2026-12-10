# Dokumentationswegweiser

Stand: 10.12.2026. Einstieg über den [aktuellen Projektstand](project_status.md).
Für Bedienung: [Einrichtung](setup.md), [Reviewablauf](frontend/review_workflow.md) und
[Grenzen](frontend/limitations.md). Für Nachweise: [Validierung](validation.md);
für den wissenschaftlichen Umfang: [Professorenabgleich](requirements/professor_brainstorming_traceability.md).

Alle 152 zuvor vorhandenen projektverwalteten Markdown-Dateien wurden technisch eingeordnet.
Der Abgleich umfasst aktuelle Aussagen, historische Nachweise und interne Navigation.
Installierte Fremdpakete, generierte Reports und externe Quellen wurden dabei nicht als
neue Dokumente oder erneut verifizierte Forschungs-/Rechtsquellen ausgegeben.

Historische Testzahlen, Quellenabrufe, Hardwarebeobachtungen und ADR-Daten bleiben datiert.
Aktuelle Softwareprüfungen ersetzen weder neue Modellmessungen noch Fach-/Hochschulfreigaben.
Interne Dateilinks und Abschnittsanker prüft `infrastructure/scripts/check_documentation.py`
automatisch im bestehenden Code-Quality-/CI-Gate.

## Start und Betrieb

- [ThesisHounds einfach erklärt](../Erklärungs.md)
- [ThesisHounds](../README.md)
- [Architektur und Entscheidungen](architecture.md)
- [CI/CD-Pipeline und Merge-Schutz](ci-cd.md)
- [Entwicklungsregeln für das ThesisHounds-Team](contributing.md)
- [Wissenschaftliche Evaluation: Verfahren und Grenzen](evaluation.md)
- [Datenschutz und Sicherheitsgrenzen](security.md)
- [Einrichtung, API und Serverbetrieb](setup.md)
- [Tatsächlich ausgeführte Validierung](validation.md)

## Architektur und Workflow

- [Mandatory and adaptive assessment agents](architecture/adaptive_agents.md)
- [Kontrollierte Review-Eskalation](architecture/adaptive_escalation.md)
- [Advanced Review: Audit und priorisierter Verbesserungsdurchlauf](architecture/advanced_review_audit.md)
- [Run the independent reviewer workflow](architecture/assessment_mvp.md)
- [Herkunft und Konfiguration jeder Begutachtung](architecture/assessment_provenance.md)
- [Konzept und Funktionsweise der Teilsysteme](architecture/concept_and_diagrams.md)
- [Lokales, dokumentbezogenes Kontextmanagement](architecture/context_management.md)
- [Evidence validation and adversarial review](architecture/evidence_validation.md)
- [Versionierte Erwartungsdokumente](architecture/expectation_documents.md)
- [Human decision ledger](architecture/human_decision_ledger.md)
- [Human-first assessment: implementation plan and security boundary](architecture/human_first_assessment.md)
- [Professor feedback delivery status](architecture/implementation_status.md)
- [Independent reviews](architecture/independent_review.md)
- [Controlled model provisioning](architecture/model_provisioning.md)
- [Model routing and capability evidence](architecture/model_routing.md)
- [Professor feedback: gap analysis and delivery scope](architecture/professor_feedback_gap.md)
- [Review embargo](architecture/review_embargo.md)
- [Rubric Understanding Engine](architecture/rubric_understanding.md)
- [Wissenschaftliche Konsistenz und Evidenzqualität](architecture/scientific_consistency.md)
- [Scientific Finding Quality Gate, NLI, Counter-Evidence und Mehrschicht-Schutz](architecture/scientific_quality_gate.md)
- [Semantische adaptive Prüfplanung vom 27. November 2026](architecture/semantic_adaptive_planning.md)
- [Local and university deployment](architecture/university_deployment.md)

## Gutachteroberfläche

- [Barrierefreiheit](frontend/accessibility.md)
- [API-Anbindung](frontend/api_integration.md)
- [Frontend-Architektur und Gap Analysis](frontend/architecture.md)
- [Komponenten und Zuständigkeiten](frontend/components.md)
- [Designsystem](frontend/design_system.md)
- [Human-first review workspace](frontend/human_review_workflow.md)
- [Grenzen und Abnahme](frontend/limitations.md)
- [Navigation und Sitzungszustand](frontend/navigation.md)
- [Begutachtungsworkflow](frontend/review_workflow.md)
- [Frontendsicherheit und Datenschutz](frontend/security.md)
- [Frontendtests und Sichtprüfung](frontend/testing.md)

## Institution und Anforderungen

- [Versionierte Kriterieninterpretationen und Erwartungen](../config/institutions/dhbw/mosbach/academic_context/README.md)
- [config/institutions/dhbw/mosbach/wirtschaftsinformatik/README.md](../config/institutions/dhbw/mosbach/wirtschaftsinformatik/README.md)
- [Anwendbarkeit und Mosbach-First](dhbw/applicability_matrix.md)
- [Versionierte Bewertungsprofile und Freigabe](dhbw/assessment_profiles.md)
- [Offizielle Mosbacher Quellen](dhbw/mosbach_sources.md)
- [Offene Hochschulentscheidungen](dhbw/open_questions.md)
- [Quellenstände und SHA-256](dhbw/source_versions.md)
- [Professoren-Brainstorming: Quellenabgleich und Umsetzung](requirements/professor_brainstorming_traceability.md)
- [Requirements traceability and engineering gap analysis](requirements/traceability.md)
- [Questions for Herrn Sturm and other reviewers](stakeholders/open_questions.md)

## Evaluation

- [Einzelkomponentenablation und Architekturvergleich](evaluation/ablation_studies.md)
- [Advanced Review: Lieferstand und tatsächliche Ergebnisse](evaluation/advanced_review_results.md)
- [Automation and anchoring bias protocol](evaluation/automation_bias.md)
- [Metrics and denominators](evaluation/benchmark_metrics.md)
- [Benchmark: Quellenextraktion und Verifikation](evaluation/citation_benchmark.md)
- [Komplementarität statt bloßer Übereinstimmung](evaluation/complementarity.md)
- [Lasttest paralleler wissenschaftlicher Modellanfragen](evaluation/concurrent_agent_benchmark.md)
- [Consistency and controlled variation](evaluation/consistency_testing.md)
- [Scientific evaluation plan](evaluation/evaluation_plan.md)
- [Experiment design](evaluation/experiment_design.md)
- [Lokale Fairness- und Neutralitätstests](evaluation/fairness.md)
- [Benchmark: konservative Formalienprüfung](evaluation/formal_compliance_benchmark.md)
- [Human–AI reliance experiment protocol](evaluation/human_ai_reliance.md)
- [Strukturiertes lokales Gutachterfeedback](evaluation/human_feedback.md)
- [Vergleichsprotokoll: Ollama, vLLM und Magnitude](evaluation/inference_engine_comparison.md)
- [Mehrere unabhängige menschliche Referenzen](evaluation/interrater_reliability.md)
- [Limitations and outstanding prerequisites](evaluation/limitations.md)
- [Capability benchmark protocol and matrix](evaluation/model_benchmarks.md)
- [Mosbach-/Quellen-Ergebnisse und Sicherheitsgrenzen](evaluation/mosbach_results.md)
- [Parallele Prüfungen: Implementierung und überprüfte Ergebnisse](evaluation/parallel_review_results.md)
- [Ressourcen und robuste Verarbeitung](evaluation/performance.md)
- [Reproduzierbare Prompt-Injection-Control-Ablation](evaluation/prompt_injection_benchmark.md)
- [Öffentliche Forschungsdaten Implementierung und Prüfergebnisse](evaluation/public_research_results.md)
- [Quantisierungsvergleich: noch keine Messwerte](evaluation/quantization_benchmark.md)
- [Scientific engineering results](evaluation/results.md)
- [Gutachterwerkzeuge: Lieferstand und lokale Prüfung](evaluation/reviewer_productivity_results.md)
- [Kalibrierung und Bewertungsstabilität](evaluation/rubric_calibration.md)
- [Wissenschaftliche Begutachtung Implementierung und Prüfungen](evaluation/scientific_reasoning_results.md)
- [Evaluation lokaler NLI- und Security-Classifier-Kandidaten](evaluation/security_classifier_and_nli_evaluation.md)
- [Scientific workflow security evaluation](evaluation/security_evaluation.md)
- [Document Security: ausgeführte Prüfungen am 27.11.2026](evaluation/security_results.md)
- [Semantische adaptive Planung Prüfstand vom 27. November 2026](evaluation/semantic_planning_results.md)
- [Synthetic cases and coverage](evaluation/test_cases.md)
- [vLLM-Performance: Protokoll und Ergebnisstand](evaluation/vllm_performance.md)

## Forschung

- [Automation bias: evidence and design implications](research/automation_bias.md)
- [Lokale mehrstufige Quellenprüfung](research/citation_verification.md)
- [Existing solutions and selection](research/existing_solutions.md)
- [Technische Entscheidungsmatrix](research/framework_comparison.md)
- [Kostenlose Rechercheprovider und tatsächlich freigegebener Umfang](research/free_api_providers.md)
- [Literaturprüfung zur Professoren-Diskussionsgrundlage](research/literature_review.md)
- [Lokale wissenschaftliche Daten und Werkzeuge](research/local_scientific_infrastructure.md)
- [Empirical model selection](research/model_evaluation.md)
- [Parallele wissenschaftliche Prüfungen und gemeinsames Ergebnis](research/parallel_scientific_checks.md)
- [Verified source register](research/references.md)
- [Recherchegrenze](research/research_privacy.md)
- [Wissenschaftliche Gutachterwerkzeuge: Betrieb, Quellen und Grenzen](research/reviewer_productivity_tools_2026-11-28.md)
- [RubiSCoT: kontrollierte ThesisHounds-Adaption](research/rubiscot_analysis.md)
- [Wissenschaftliche Datenquellen Zugang und Auswahl](research/scientific_sources_2026-11-27.md)
- [State of the art: scoped engineering review](research/state_of_the_art.md)

## Datenschutz und Sicherheit

- [Agenten- und Modellberechtigungen, 27.11.2026](security/agent_security.md)
- [Data classification and information flow](security/data_classification.md)
- [Data flow and lifecycle](security/data_flow.md)
- [Datenverarbeitungsübersicht – Entwurf](security/data_processing_overview.md)
- [Data retention and deletion](security/data_retention.md)
- [DHBW Mosbach: vertrauliche Prüfungsarbeiten](security/dhbw_mosbach_requirements.md)
- [Datenschutz-Folgenabschätzung: Vorprüfung – Entwurf](security/dsfa_precheck.md)
- [Sicherheitsprüfung externer Forschungsframeworks](security/external_framework_review.md)
- [Datenschutz- und Sicherheits-Gap-Analysis](security/gap_analysis.md)
- [Erneutes Privacy-/Security-Hardening: lokale Ergebnisse](security/hardening_results.md)
- [Incident response](security/incident_response.md)
- [Inferenzcaches und Kontextisolation](security/inference_cache_isolation.md)
- [Legal and organizational open questions](security/legal_open_questions.md)
- [Rechtliche Prüfgrundlage – keine Freigabe](security/legal_requirements.md)
- [Magnitude Security Review](security/magnitude_security_review.md)
- [Modellsicherheit und reale Betriebsgrenze](security/model_security.md)
- [Model supply chain](security/model_supply_chain.md)
- [Network isolation](security/network_isolation.md)
- [Offene organisatorische Fragen](security/open_organizational_questions.md)
- [Lokaler PDF-Eingang und Originalansicht](security/pdf_security.md)
- [Privacy architecture](security/privacy_architecture.md)
- [Privacy test results](security/privacy_test_results.md)
- [Production readiness: BLOCKED](security/production_readiness.md)
- [Prompt Injection und Bewertungsintegrität](security/prompt_injection.md)
- [Vertraulichkeitsgrenze bei Quellen und GROBID](security/research_privacy.md)
- [Review access control and residual risk](security/review_access_control.md)
- [Risk register](security/risk_register.md)
- [Sicherheitsfreigabe-Checkliste – nicht erteilt](security/security_release_checklist.md)
- [Sperrvermerk policy](security/sperrvermerk_policy.md)
- [Technische und organisatorische Maßnahmen – Entwurf](security/technical_organizational_measures.md)
- [Threat model and trust boundaries](security/threat_model.md)
- [Entwurf technischer und organisatorischer Maßnahmen](security/toms_draft.md)
- [vLLM Security Review](security/vllm_security_review.md)

## Infrastruktur

- [GPU-Anforderungen und beobachtete Hardware](infrastructure/gpu_requirements.md)
- [HPC-Cluster der DHBW Mosbach (Batch-Jobs)](infrastructure/hpc.md)
- [Magnitude: optionaler lokaler PUBLIC-Pilot](infrastructure/magnitude.md)
- [Modellidentität und Serving](infrastructure/model_serving.md)
- [Mehrmodellbetrieb und Vertrauensgrenzen](infrastructure/multi_model_deployment.md)
- [Ressourcenmanagement](infrastructure/resource_management.md)
- [Optionale vLLM-Integration](infrastructure/vllm.md)

## Entscheidungshistorie

- [ADR 001: Independent assessment as a separate bounded workflow](decisions/001-independent-assessment-mvp.md)
- [ADR 002: Explicit university inference, closed public research and scoring](decisions/002-inference-and-research-boundaries.md)
- [ADR 003: Privacy-first empirical model routing with explicit manual fallback](decisions/003-evidence-based-routing.md)
- [ADR 004: Mandatory criterion coverage, bounded supplements and adversarial review](decisions/004-mandatory-coverage-and-adversarial-review.md)
- [ADR 005: Source spans and offline verification before enabling richer parsers](decisions/005-source-spans-and-offline-verification.md)
- [ADR 006: Shared A-E experiment inputs and explicit missing human references](decisions/006-comparable-synthetic-experiments.md)
- [ADR 007: quellengebundene Mosbach-Regeln und lokale Bibliografie](decisions/007-mosbach-rules-and-offline-citations.md)
- [ADR 008: Ollama beibehalten, Magnitude nach Laufzeitnachweis erneut prüfen](decisions/008-inference-engine-selection.md)
- [ADR 009: Optionaler vLLM-PUBLIC-Pilot im vorhandenen Gateway](decisions/009-optional-vllm-serving.md)
- [ADR 010: Magnitude als optionalen PUBLIC-Pilot anbinden](decisions/010-magnitude-public-pilot.md)

## Entwicklungsreview

- [Pull-Request-Vorlage](../.github/pull_request_template.md)
