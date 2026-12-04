Read when generating printable documents (tax invoice, receipt, PO, goods receipt), PDFs, Excel exports or large reports.

# Documents and reports (user rules)

1. **Thai PDF:** embed a Thai font (e.g. Sarabun, TH Sarabun New, IBM Plex Sans Thai); never rely on system fonts. Check Thai line breaking (no spaces between words) and that tone marks are not clipped.
2. **Amount in words:** totals print as Thai text, e.g. `หนึ่งพันสองร้อยบาทถ้วน`, `...บาทห้าสิบสตางค์`. Use one shared, tested function: cover 1, 11, 21 (เอ็ด), 20 (ยี่สิบ), millions, and satang.
3. **Tax invoice fields (ใบกำกับภาษี):** the words "ใบกำกับภาษี"; seller name, address, tax ID and branch; buyer name, address, tax ID and branch (when the buyer is VAT-registered); document number; issue date; item description, quantity and value; VAT shown separately. All values come from the document snapshot, not live masters.
4. **Original and copy:** the first print is the original; later prints show "สำเนา" (copy). Each print writes `audit_logs` (who, when, count).
5. **Large reports and exports:** run as a queued job, write the file to private S3, notify the user and serve it through a short-lived presigned URL. Excel via the stack's xlsx library with real number/date cells, not text.
