Read when designing or changing tables for business data: masters, documents (goods receipt, PO, invoice, delivery, payment), or anything multi-company.

# Business schema conventions (user rules)

Apply together with the SKILL.md rules (ORM only, ULID/UUID keys, master data + FK, unique/index, document numbers).

## Rules

1. **Audit columns on every table:** `created_at`, `updated_at`, `created_by`, `updated_by` (`*_by` = FK to `users`, nullable only for system jobs). Set them in one place (ORM timestamps + a model hook/base class), not per controller.
2. **Documents are header + lines (ask first):** header table (`goods_receipts`) and line table (`goods_receipt_lines`) with FK to the header, `onDelete` CASCADE. Lines reference masters by FK (product, unit, warehouse) and keep snapshot columns for price/qty/unit at document time. Line has `line_no` unique per header.
3. **Document status is master data (ask first):** `document_statuses` (`DRAFT`, `APPROVED`, `POSTED`, `VOID`), header stores `status_id` FK. Only allowed transitions (DRAFT → APPROVED → POSTED; DRAFT/APPROVED → VOID). POSTED and VOID documents are read-only: corrections are a new reversing/adjusting document, never an edit.
4. **Company scoping:** every master and transaction table has `company_id` (FK to `companies`: TOA, Captain). Every query filters by the current company through a shared ORM scope/repository, never ad hoc. Unique constraints include `company_id`.
5. **Money and quantity are decimal, never float:** money `decimal(18,2)`, quantity/unit price `decimal(18,4)`, rates `decimal(9,6)`. Use the language's decimal type end to end (Prisma `Decimal`, Drizzle `numeric` → string, PHP `brick/math` or string cast, Python `Decimal`, Go `shopspring/decimal`).

6. **Audit log table (required):** every create, update, delete/deactivate and status change on masters and documents writes one row to `audit_logs`. Audit columns (rule 1) are not a substitute: they keep only the last change.
   - Columns: `id` (ULID/UUID), `company_id`, `auditable_type` (table/model), `auditable_id`, `action` (`CREATE`, `UPDATE`, `DELETE`, `STATUS_CHANGE`), `old_values` and `new_values` (JSON, changed fields only), `user_id` (FK), `ip_address`, `user_agent`, `request_id`, `created_at`.
   - Written in the same transaction as the change, from one central place: ORM hooks/observers (Eloquent observers or `owen-it/laravel-auditing`, Django `django-auditlog`/`django-simple-history`, SQLAlchemy events, Prisma `$extends` query extension, GORM `AfterCreate`/`AfterUpdate`/`AfterDelete` hooks). Never per controller.
   - Append-only: the app never updates or deletes audit rows; no edit screen.
   - Never log secrets or sensitive values (passwords, tokens, national ID, bank account): mask or omit them.
   - Indexes: `(auditable_type, auditable_id, created_at)`, `(user_id, created_at)`, `(company_id, created_at)`.
   - Retention and archiving (e.g. monthly partitions, move rows older than N years): ask the user.

7. **Naming:** tables `snake_case` plural (`goods_receipts`, `goods_receipt_lines`); FK columns `<singular_table>_id` (`product_id`); booleans `is_*`/`has_*`; dates `*_date`, timestamps `*_at`; master business key column is `code`.
8. **Master seeders:** reference masters (statuses, document types, units, companies) are created by idempotent seeders (upsert by `code`), committed with the migration that needs them. Never hand-insert master rows in production.
9. **Attachments:** files go to object storage (S3 or the project's storage); the DB stores only metadata in `attachments` (`storage_key`, `original_name`, `mime_type`, `size`, `checksum`, uploader, polymorphic owner `attachable_type`/`attachable_id`). Never store file bytes in the database.
10. **Backup before risky production migrations:** before a migration that drops, renames or changes the type of a column/table on production, confirm a fresh backup/snapshot exists and how to restore it; state it in the migration PR.

## Ask first

11. **Stock as a ledger:** if the system tracks inventory, every movement (receive, issue, transfer, adjust) is a row in `stock_movements` with FK to its source document line, product, warehouse and signed `qty`. On-hand balance is derived from movements (or a summary table rebuilt from them), never edited directly.
12. **Personal data (PDPA):** list the columns holding personal data (names, phone, email, national ID, address). Mask on display/export by default, encrypt highly sensitive ones (national ID, bank account) with the ORM's encrypted cast/field, exclude them from logs and audit values, and provide a delete/anonymize path for erasure requests.
13. **Bilingual master names:** if the UI must show Thai and English, masters carry `name_th` and `name_en` (no single `name` + translation table unless the user asks).

## Recommended

14. **Optimistic locking:** `version` integer on headers and masters; every update checks and increments it (`WHERE id = ? AND version = ?` through the ORM), and a mismatch returns a "modified by someone else" error instead of overwriting.
15. **Time:** store timestamps in UTC (`timestamptz` / timezone-aware), convert to Asia/Bangkok only for display and for date-based periods. Business dates (`document_date`, `due_date`) are `date` columns with no time part.
