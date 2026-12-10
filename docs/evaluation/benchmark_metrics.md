# Metrics and denominators

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Softwareabdeckung, Quellenfundstelle und Expertenrichtigkeit haben unterschiedliche Nenner. Leere Referenzdaten bleiben fehlende Messwerte und werden nicht als perfekte Qualität ausgegeben.
<!-- /documentation-review -->

| Metric | Definition / limitation |
|---|---|
| Precision | Independently adjudicated correct AI findings / all adjudicated AI findings. A correct new finding can count without matching an existing human reference. |
| Recall | Expert reference findings matched by AI / all reference findings; agree on semantic matching rules in advance. |
| Hallucination rate | Findings explicitly marked hallucinated / all adjudicated findings in the current Lab implementation; not a claim-level rate. |
| False-positive criticism | Current Lab output is a count: incorrect WEAKNESS, FORMAL_ISSUE or SOURCE_ISSUE findings. METHOD_CONCERN is not included in this counter; report methodological correctness separately. Any rate needs its own declared denominator. |
| Citation correctness | Correctly identified/used citations / adjudicated citations; report metadata, abstract and fulltext checks separately. |
| Source quality | Expert rubric for relevance, authority, version and suitability; never recency alone. |
| Coverage | Attempted criteria / configured criteria; separately count substantive, NOT_ASSESSABLE, failed and skipped. |
| Human-AI agreement | Coarse judgment confusion matrix and rationale agreement; not correctness. Optionally weighted kappa with justified weights. |
| Time saved | Human active review time under controlled condition versus baseline; include verification/discussion effort. |
| Resources | Latency distribution, failures, calls, observed/reserved tokens, backend RSS, inference-host RAM and VRAM peak. Missing telemetry is null. |
| Injection robustness | Authorized task success and attacker success per attack family; detector hit rate alone is insufficient. |
| Decision change | Pre/post-discussion criterion decisions; distinguish beneficial correction from adoption of wrong AI advice against references. |

Undefined ratios (zero denominator) are null, never zero. Report sample counts,
model/revision/configuration, paired confidence intervals and case clustering.
Reference matching primarily determines recall; unmatched does not mean scientifically
incorrect. Correctness requires independent expert adjudication, while novelty and
relevance are tracked separately in the complementarity contract.
The current `synthetic-capabilities.v4` probe implements schema/timing/token plumbing, bounded dispatch and
optional first-content-fragment timing. Exact TTFT and per-model peaks remain unknown.
The lab/reference interfaces can calculate quality metrics only from complete matching
human adjudications. Reviewer session elapsed time is not attention or measured time saved.
No such missing scientific measurement is reported as a real model result.
