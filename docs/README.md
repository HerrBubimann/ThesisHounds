# Dokumentation

Stand: 13.12.2026. Jede Frage hat hier einen zuständigen Einstieg. Technischer
Funktionsstand, tatsächlich ausgeführte Prüfungen und fachliche Zielentwürfe
werden getrennt geführt. Alte Zwischenberichte sind in die aktuellen Themen
eingearbeitet oder entfernt; Architekturentscheidungen bleiben als datierte Begründungen erhalten.

## Einstieg und Betrieb

| Thema | Zuständige Dokumentation |
|---|---|
| Projektüberblick | [README](../README.md) und [Einfach erklärt](../Erklärungs.md) |
| Installation, Server und Piloten | [Setup](setup.md), [Infrastruktur](infrastructure/model_serving.md) |
| Aktueller Lieferstand und Grenzen | [Implementierungsstatus](architecture/implementation_status.md) |
| Tatsächliche Testnachweise | [Validierung](validation.md) |
| Mitarbeit und CI | [Entwicklungsregeln](contributing.md), [CI/CD](ci-cd.md), [AGENTS.md](../AGENTS.md) |

## Architektur und Bedienung

| Thema | Zuständige Dokumentation |
|---|---|
| System und Datenfluss | [Architektur](architecture.md), [interaktiver Workflow](architecture/gesamtkonzept_workflow.html) |
| Menschliche Erstbewertung und Zustände | [Human-First](architecture/human_first_assessment.md) |
| Serverseitige Offenlegung | [Embargo](architecture/review_embargo.md) |
| Evidenz, wissenschaftliche Kandidaten und V1–V5 | [Wissenschaftliche Konsistenz](architecture/scientific_consistency.md) |
| Versionen und Entscheidungen | [Provenienz](architecture/assessment_provenance.md), [Ledger](architecture/human_decision_ledger.md) |
| Kontext, Methoden und Modelle | [Kontext](architecture/context_management.md), [adaptive Planung](architecture/semantic_adaptive_planning.md), [Routing](architecture/model_routing.md) |
| Frontend | [Architektur](frontend/architecture.md), [Bedienablauf](frontend/review_workflow.md), [API](frontend/api_integration.md), [Tests](frontend/testing.md) |
| PDF-Upload und Extraktionsvorschau | [PDF-Grenzen](security/pdf_security.md), [Einrichtung](setup.md#pdf-upload-für-freigegebene-testdateien), [Bedienung](frontend/review_workflow.md) |
| Entscheidungsbegründungen | [ADR-Verzeichnis](decisions/README.md) |

## Wissenschaft, Sicherheit und Freigaben

| Thema | Zuständige Dokumentation |
|---|---|
| Evaluationsverfahren und Aussagegrenzen | [Evaluation](evaluation.md), [Studienplan](evaluation/evaluation_plan.md), [Metriken](evaluation/benchmark_metrics.md) |
| Quellen und lokale Werkzeuge | [Quellenregister](research/references.md), [lokale Infrastruktur](research/local_scientific_infrastructure.md), [Zitationsprüfung](research/citation_verification.md) |
| DHBW-Quellen und Profile | [Quellenstände](dhbw/mosbach_sources.md), [Profilfreigabe](dhbw/assessment_profiles.md), [Katalog](../Prüffragen/thesishounds_bewertungsframework_konzept.md) |
| Sicherheitsmodell und Betriebssperren | [Sicherheit](security.md), [Bedrohungsmodell](security/threat_model.md), [Produktionsvoraussetzungen](security/production_readiness.md) |
| Offene fachliche/organisatorische Entscheidungen | [Gemeinsame Entscheidungsliste](stakeholders/open_questions.md) |
| Anforderungen und Mindesttests | [Traceability](requirements/traceability.md) |
| Zielbild und Originalanforderungen | [2.0-Entwurfsquellen](../ThesisHounds_2_Implementation/README.md) |

## Pflege

Neue Funktionen aktualisieren die zuständige Themendatei statt einen weiteren
Lieferbericht anzulegen. Messwerte gehören mit Datum, Umfang und Grenzen nach
`validation.md`; fachliche Freigaben nach `stakeholders/open_questions.md` und in
die zugehörigen Freigabebelege. Ein geplanter Baustein wird nicht durch einen Test
oder eine Dokumentationsänderung zum freigegebenen Produktmerkmal.
