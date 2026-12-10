# Scientific evaluation plan

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die historische Planung wird durch die implementierten A–E- und getrennten Methodikbedingungen konkretisiert. Eine Humanstudie mit unabhängigen Referenzen ist weiterhin nicht ausgeführt.
<!-- /documentation-review -->

Status: protocol proposal, 2026-11-26; no participants, reference labels or outcomes yet.

Current comparison axes are explicit: architecture A is the simple batch prompt, B
criterion-wise single-model review, C fixed model assignments, D bounded adaptive
specialists and E the existing escalation/independent-verification workflow. Separately,
compare catalog/rubiscot/anchors on the same D core; anchors require frozen calibration
and evaluation partitions. The old proposal's future research variant does not rename E.
Evaluate the complete independent-human-review workflow separately before attributing
effects to model diversity, calibration or safeguards.

Use identical documents, versioned criteria and frozen model artifacts. Start with
synthetic documents. Real approved test works require consent/data authority,
retention rules and access controls (PROD-1). Obtain two independent expert reference
reviews and adjudicate disagreements without showing AI labels. Include acceptable
alternative judgments instead of assuming one textual answer is uniquely correct.

Preregister primary outcomes (unsupported criticism rate and supported-finding
recall), budgets, sample size/power rationale, exclusions and matching procedure.
Stratify by PA1/PA2/BA and topic only after official criteria are known. Randomize
configuration order and repeat model runs. Keep prompts, outputs, failure events,
human annotations, timing and hashes in controlled research storage. CI uses only
synthetic fixtures and supplies no evidence of educational validity.

Use a separate participant experiment for automation bias; see `automation_bias.md`.
Report descriptive results and uncertainty, missingness and resource costs. Causal
claims require suitable randomized conditions and adequate experimental power.
