# ThesisHounds development rules

Read `docs/contributing.md` and the current status in
`docs/architecture/implementation_status.md` before changing the workflow.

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
- Use `docs/README.md` to find the canonical document for each topic. Update it
  instead of adding another iteration report; keep measured results in `docs/validation.md`
  and remove superseded duplicate plans with their references updated.
- Additive migrations must preserve existing rows and roll back on failure. Do not
  reset user data, push, deploy or publish without a corresponding user instruction.

Validation: `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov`,
`.venv/Scripts/python.exe -m ruff check .` and `-m ruff format --check .`.
On Linux use `.venv/bin/python`. Windows test fixtures require writable OS temp
directories outside the repository; do not weaken source-storage restrictions.
