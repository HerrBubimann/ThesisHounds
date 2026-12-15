# Changelog

## 2026-12-13 — Dokumentation konsolidiert

- 58 überholte Zwischenberichte, doppelte Abläufe und erledigte Meta-Aufträge entfernt.
- Aktuelle Architektur, Human-First, Evidenz, Evaluation, Sicherheit und offene
  Entscheidungen in zuständigen Themendateien gebündelt; README gekürzt.
- Dokumentations- und ADR-Index sowie Einordnung der unveränderten 2.0-Entwurfsquellen ergänzt.
- API-Referenz zentralisiert, Katalogfragen ausschließlich im YAML definiert und
  den letzten tatsächlichen Teststand statt alter Zwischenstände geführt.
- Relative Dateilinks und Abschnittsanker geprüft. Anwendungscode bei dieser
  Bereinigung unverändert; die letzte vollständige Testsuite wurde nicht erneut behauptet.

## 2026-12-12 — ThesisHounds 2.0 foundation

- Added versioned scientific graph, seven-state question and unified finding
  contracts, V1–V5 audit projection and extractive synthesis to the existing
  independent review workflow. Exact duplicate grouping retains provenance.
- Added additive SQLite migration 001, atomic leased/idempotent jobs and ledger
  mirroring. Runtime stays in-memory; file persistence is not production-enabled.
- Preserved all catalog IDs and human-only questions; draft coverage is explicit.
  Added eleven disabled method profiles and local reference/dataset safeguards.
- Added embargo-protected scientific-evidence API and evidence-first UI with
  optional category differences. No new AI grading, online research or deployment.
- See [implementation status](docs/architecture/implementation_status.md) and
  [validation](docs/validation.md) for actual checks and remaining release blockers.
- Removed the unused fixed-sequence LangGraph wrapper and its orjson/LangSmith/SDK
  dependency closure after the dependency audit; kept retained pins/hashes unchanged.
  The legacy seven-stage workflow now runs directly in Python (ADR 012).
