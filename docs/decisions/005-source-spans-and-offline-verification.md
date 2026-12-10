# ADR 005: Source spans and offline verification before enabling richer parsers

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Entscheidungshistorie: Datum, Annahmescope und damalige Alternativen bleiben erhalten. Die aktuellen Änderungen integrieren Kriterien, Oberfläche und Evaluation in dieselben bestehenden Vertrauensgrenzen.
<!-- /documentation-review -->

Status: accepted for synthetic engineering MVP, 2026-11-26. OFF-3/4/5.

Problem: page numbers/quotes can be invented, absence claims require context,
and bibliographic metadata does not prove that a source supports an argument.

Decision: use one shared deterministic evidence function, exact local text spans
and conservative section/block metadata. Expose source navigation only through the
existing assessment authorization and result embargo. Offer local snapshot-based
DOI/version/retraction/quotation checks with explicit inspection scope. Never infer
semantic support or source irrelevance from age. Public research remains closed.

Consequences: typed PDF objects may still be unreliable; this release has no new
PDF/OCR ingress. Docling/PyMuPDF are researched candidates, not installed or approved
parsers. Operator-provided snapshots need independent provenance review and refresh.
No external research request is derived from confidential thesis contents.

## Implementation follow-up, 2026-11-28

The controlled registered PUBLIC-PDF worker and protected original viewer now extend
source admission. Docling/PyMuPDF and private OCR remain unapproved candidates.
Exact text offsets are separate from unverified PDF geometry; browser rendering is not
an independent security raster comparison. [Current PDF boundary](../security/pdf_security.md).
