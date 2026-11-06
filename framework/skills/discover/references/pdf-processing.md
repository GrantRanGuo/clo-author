# Reading PDFs

Preserve the source PDF under `reference/` and its bibliographic identity; follow `framework/rules/reference.md` for verification records.

1. Open the original with the active host's available PDF viewer, reader, or text-extraction tool. Check page count and whether the document has extractable text. Use the tool's documented limits; do not assume another host's `Read` API or page syntax.
2. Read the requested material directly. Use bounded page ranges when needed and continue until the requested coverage is complete. Track printed page labels separately from PDF page indices. Inspect rendered pages for equations, tables, figures, or layout that extracted text cannot reliably preserve.
3. If direct reading fails, diagnose the affected pages. Use available OCR or temporary page extracts when necessary; record OCR uncertainty and verify consequential quotations and numbers against the page image. Split only when a tool limitation requires it, into a temporary directory without overwriting the source or imposing an arbitrary five-page rule.
4. Record what was actually read and any unreadable or unverified pages. A targeted review may omit unrelated sections; a full-document request must retain its full scope, including relevant appendices. Do not silently substitute extraction or a selective scan for complete reading.

Check tool availability before invoking command-line utilities. Do not suppress extraction errors. If a required page remains unreadable, state the exact gap and request a replacement only when it prevents the requested work. Carry page-level citations and evidence status into the literature record.
