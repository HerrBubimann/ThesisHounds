# ThesisHounds development rules

Read `docs/entwicklung_und_ci.md`, `docs/status_und_validierung.md`,
`docs/gesamtkonzept.md` (Florian v1.3 Ground Truth) and `docs/dokumentationskonzept.md`
before changing the workflow or documentation.

- Extend `AssessmentWorkflow`, its ACL/embargo gate and `LLMGateway`; do not create
  another assessment store, model transport, agent framework or grading engine.
- Preserve independent human review, immutable snapshots, explicit release,
  MANUAL_ONLY, human final decisions and PA1/PA2/BA. Human inputs never enter the
  independent AI branch. Every generated-content route must call `released()`.
- Preserve catalog IDs and human-only questions. Draft profiles, thresholds,
  weights and normative rules need accountable subject approval before activation.
- A quote match establishes location only. Keep counterevidence and uncertainty.
  Failed search is UNCLEAR; extraction loss is NOT_VERIFIABLE. No AI grades.
- Use only synthetic fixtures or authorized public test material. No confidential
  documents, content logs, network research or automatic training. Runtime cases
  remain volatile; the SQLite evidence library is not a production persistence grant.
- Code, response models, targeted regression/security tests and affected existing
  documentation belong in the same change. Report actual tests and blocked gates.
- Documentation follows `docs/dokumentationskonzept.md` and the 12 fixed slots in
  `docs/README.md`: update the matching canonical file instead of creating new
  `.md`/`.html` files or competing concept variants. Temporary meeting notes or
  one-off reports (only when requested) go exclusively into `docs/berichte/` as
  `YYYY-MM-DD_kurztitel.md` (non-normative, no HTML). Keep SOLL
  (`docs/gesamtkonzept.md`), IST & measured tests (`docs/status_und_validierung.md`)
  and decisions/open questions (`docs/entscheidungen_und_offene_fragen.md`) strictly
  separate, and remove superseded duplicates with updated links.
- Additive migrations must preserve existing rows and roll back on failure. Do not
  reset user data, push, deploy or publish without a corresponding user instruction.

Validation: `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov`,
`.venv/Scripts/python.exe -m ruff check .`, `-m ruff format --check .`,
`infrastructure/scripts/check_documentation.py` and `infrastructure/scripts/privacy_dlp.py`.
On Linux use `.venv/bin/python`. Windows test fixtures require writable OS temp
directories outside the repository; do not weaken source-storage restrictions.
