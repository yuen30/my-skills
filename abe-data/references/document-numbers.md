Read when a table holds business documents (goods receipt, PO, invoice, delivery, payment, ...) or when generating a running document number.

# Document numbers (user convention)

Documents carry a human-readable running number such as `REC26120001` (`REC` + `YY` + `MM` + `SEQ`). Prefix, format and sequence live in a table so the user can change them without a deploy.

## Ask first

Before designing a document table, ask the user and wait:
1. Use a running document number for this document type? (yes/no)
2. Prefix (e.g. `REC` for goods receipt), year type (ค.ศ. `26` or พ.ศ. `69`), sequence digits (e.g. 4), reset period (monthly, yearly, never).

## Series table (master data)

`document_number_series`, one row per company + document type:

| Column | Note |
|---|---|
| `id` | ULID/UUID per the PK rule |
| `company_id` | FK |
| `document_type` | Code, e.g. `GOODS_RECEIPT` |
| `prefix` | e.g. `REC` |
| `format` | Tokens: `{PREFIX}{YY}{MM}{SEQ}` (also `{YYYY}`, `{DD}`, `{BRANCH}`) |
| `year_type` | `AD` or `BE` (พ.ศ.) |
| `seq_length` | Zero-pad width, e.g. 4 |
| `reset_period` | `MONTHLY`, `YEARLY`, `NEVER` |
| `current_period` | e.g. `2612`; when the document's period differs, reset `last_seq` to 0 |
| `last_seq` | Last number issued |
| `is_active` | Deactivate, never delete |

Unique `(company_id, document_type)`. Document tables store the result in `document_no`, unique per company, indexed.

## Generating a number

- Inside the same DB transaction that inserts the document: lock the series row through the ORM (`lockForUpdate()`, `select_for_update()`, `clause.Locking{Strength: "UPDATE"}`; Prisma: atomic `update` with `last_seq: { increment: 1 }` inside `$transaction`), reset if the period changed, increment, format, save.
- Never `MAX(document_no) + 1`, never generate outside the transaction or on the client: both give duplicates under concurrency.
- Period (`YY`/`MM`) comes from the document date in the company timezone (Asia/Bangkok), not server UTC.
- Cancelled documents keep their number with a void status; numbers are never deleted or reused.
- Changing prefix/format applies to the next number only; existing documents are never renumbered.
