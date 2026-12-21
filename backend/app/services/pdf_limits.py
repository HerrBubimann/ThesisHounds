"""Byte limits for thesis originals; text, object, CPU and page limits remain separate."""

MAX_PDF_BYTES = 30_000_000
MAX_PDF_BASE64_CHARS = 4 * ((MAX_PDF_BYTES + 2) // 3)
PDF_IMPORT_ENVELOPE_BYTES = 8192
