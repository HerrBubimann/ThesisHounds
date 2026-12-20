# ThesisHounds development rules

Read `docs/entwicklung_und_ci.md`, `docs/status_und_validierung.md`,
`docs/gesamtkonzept.md` (v1.3 Ground Truth) and `docs/dokumentationskonzept.md`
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

## HPC model serving (DHBW cluster)

Canonical guide: `docs/setup_und_betrieb.md#app-modelldienst-auf-abruf`;
serving setup and job details are in the same canonical guide.

- Start with `run_dev.py --inference hpc`. All model calls go through
  `LLMGateway` → `VLLMProvider` → `127.0.0.1:8001`, an SSH tunnel to an on-demand
  SLURM job (`th-serve`, vLLM on a private Unix socket). There is no mock, local or
  external fallback; unavailability must surface as an error, never be masked.
- Session logic lives in `backend/app/services/hpc_serving.py`, the cluster commands in
  `infrastructure/scripts/hpc_serve.py` (`hpc_run.py serve-*`) and the job in
  `hpc_vllm_serve.sh`. Extend these; do not add another tunnel, provider or job type.
- Only model calls (`HPCServingSession.use()`/`ensure()`) submit a job; status, `discover()`
  and the reconnect watcher never do. Reconnects reopen the tunnel to the running job with
  backoff. Every exit path (idle, cancel, shutdown, `run_dev.py`) releases the GPU or leaves
  it to the job's own lease timeout. Serving controls stay embargo-neutral (human-first).
- Inspect before changing: `hpc_run.py serve-check --json` and `serve-status --json`.
  Never download engines or models, replace existing cluster services or cancel jobs
  other than your own `th-serve` without an explicit user instruction.
- Config and keys stay outside the repository (`%APPDATA%\ThesisHounds\hpc.env`,
  `serving.env`, `~/.ssh/thesishounds_known_hosts`). Keep `StrictHostKeyChecking=yes`.
  Pin host keys only with `hpc_run.py trust --fingerprint` using fingerprints the user
  confirmed. Never read private keys or print the per-session API key.
- A working connection grants no permission for confidential documents. The PUBLIC
  pilot, model approval and human-first embargo (`serving_status()`) still apply.
  Registry approvals and `serving_artifact` hashes are never invented.
- Tests use the synthetic fakes in `tests/fixtures/vllm.py` and
  `tests/unit/test_hpc_serving_session.py`. The job-script test
  `tests/integration/test_hpc_serve_job.py` runs only on Linux and may run on the cluster
  with fake `vllm`/`nvidia-smi`. Record live cluster checks in
  `docs/status_und_validierung.md`.

Validation: `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov`,
`.venv/Scripts/python.exe -m ruff check .`, `-m ruff format --check .`,
`infrastructure/scripts/check_documentation.py` and `infrastructure/scripts/privacy_dlp.py`.
On Linux use `.venv/bin/python`. Windows test fixtures require writable OS temp
directories outside the repository; do not weaken source-storage restrictions.
