---
name: abe-data
description: "ORM-only database-layer skill (no raw SQL) for Prisma (schema.prisma), Drizzle ORM, Laravel Eloquent and SQLAlchemy/Alembic. Use when adding or changing a model, column, relation or migration, writing queries or transactions, or reviewing the repository layer in a TypeScript, Laravel or Python/FastAPI project."
---

# ABE Data

One skill for every supported ORM. Detect the ORM, then read ONLY the matching reference; do not load references for ORMs the project does not use.

## Step 1: Detect the ORM

| Marker in the project | Read |
|---|---|
| `prisma/schema.prisma` or `"@prisma/client"` dependency | [prisma.md](references/prisma.md) |
| `drizzle.config.*` or `"drizzle-orm"` dependency | [drizzle.md](references/drizzle.md) |
| `artisan` + `app/Models` (Laravel) | [eloquent.md](references/eloquent.md) |
| `sqlalchemy` / `alembic` in pyproject.toml or requirements | [business-schema.md](references/business-schema.md) | Designing masters/documents: naming, audit columns, audit_logs table, seeders, attachments, stock ledger, PDPA, header + lines, status master, company scoping, decimal, optimistic locking, UTC |
| [document-numbers.md](references/document-numbers.md) | Business-document tables, running document numbers (`REC26120001`), series table, concurrency-safe generation |
| [sqlalchemy.md](references/sqlalchemy.md) |

Monorepos: detect per app/package from the file being changed, not from the repo root.

## Shared rules (apply to every ORM)

- Ask-first answers: before asking the user a project-level question, read `.agents/memory/DECISIONS.md` (project-memory); use a recorded answer, else ask and record it.
- Primary keys (user rule): ULID or UUID only, never auto-increment integers. Before creating a new table or project schema, ask the user which one (ULID or UUID) and wait for the answer; if the project already uses one, state it and confirm before following it.
- Schema design (user rule): master data + foreign keys.
  - Reference values (status, type, category, unit, province, branch, customer, product, ...) live in master tables. Transaction tables store the master row's FK, never a copied name/code string or a hard-coded list of values. Unsure whether something is master data? Ask.
  - Every reference is a real FK constraint declared through the ORM (relation + constrained column), with an index on the FK column.
  - Master rows are deactivated (`is_active` / soft delete), not deleted; FK `onDelete` is RESTRICT by default. CASCADE only for child rows owned by the parent (e.g. order lines), stated in the migration.
  - Exception: values that must stay as they were at transaction time (price, tax rate, customer name on an invoice) are copied as snapshot columns next to the FK, never instead of it.
- Unique and indexes (user rule), declared in ORM models/migrations:
  - Business keys get a DB unique constraint, not only an app check: master `code`, email, document/invoice number, tax ID. Scope it where needed (composite with `company_id`/tenant). With soft delete, make it unique among live rows (partial unique `WHERE deleted_at IS NULL`, or include `deleted_at`), per what the ORM supports.
  - Index every FK column, plus columns used in frequent `WHERE`, `JOIN` and `ORDER BY` (e.g. `status_id`, `created_at`, `document_date`). Composite index order: equality columns, then range, then sort.
  - No index on a low-cardinality column alone (boolean, small status set); combine it into a composite. Don't add indexes that no query uses; each one slows writes.
  - Check with the ORM's explain (`->explain()`, `.explain()`) on realistic data before and after. Adding an index to a large production table: ask the user about online/concurrent creation first.
- Business schema (user rules): audit columns on every table, `company_id` scoping, decimal money/qty, an append-only `audit_logs` table written from ORM hooks for every change, and (ask first) header + lines documents with a status master; naming conventions, idempotent master seeders, attachments in object storage, backup before risky production migrations; ask first about stock ledger, PDPA personal data and bilingual names; also `version` optimistic locking and UTC timestamps. See [business-schema.md](references/business-schema.md).
- Document numbers (user rule): before designing a business-document table, ask whether it needs a running number like `REC` + `YYMM` + `SEQ` from an editable series table; see [document-numbers.md](references/document-numbers.md).
- Thai business (user rules): VAT rate from master with rounding asked (per line or per document), withholding tax master, tax ID checksum, 5-digit branch code, address master, fiscal periods with closing. See [thai-business.md](references/thai-business.md).
- ORM only (user rule). All DB access goes through the project's ORM (models, relations, query builder): Prisma, Drizzle, Eloquent, SQLAlchemy, Django ORM, GORM, or the stack's equivalent. No raw SQL strings: no `$queryRaw`/`$executeRaw`, `DB::select`/`DB::statement`, `text()`/`session.execute("...")`, `cursor.execute`, `sql.raw`, `.raw()`/`.extra()`, `db.Raw`/`db.Exec`. Schema changes go through the ORM's migration tool (`prisma migrate`, `drizzle-kit generate`, `artisan make:migration`, `alembic revision --autogenerate`, Django `makemigrations`, GORM migrator or the project's migration tool); no hand-written SQL migrations. If something truly cannot be expressed with the ORM (e.g. PostGIS functions, DB-specific features), STOP and ask the user before using any raw SQL. If approved, it must be parameterized and isolated in the infrastructure repository with a comment explaining why.
- Detect the installed version first (lockfile / resolved package, not just the constraint) and state it before giving version-specific guidance. If detection is impossible, say so instead of guessing.
- Never edit a migration that has already been applied; add a new one.
- Avoid N+1: eager load relations explicitly instead of lazy loading inside loops.
- Wrap multi-write operations in a transaction; the application layer owns the boundary, repositories do not commit on their own.
- Access data through a repository layer (not directly from controllers/handlers); layout follows `project-structure`.
- Do not invent APIs or config keys; verify against the docs for the detected version.

## Sibling skills

- `project-structure` — where files and folders go (layout, layering) for every stack.
- `abe-framework` — framework code around the data layer (Laravel, Django, Hono, Next.js, ...).

## Reference routing

| File | Read when |
|---|---|
| [thai-business.md](references/thai-business.md) | Thai VAT, withholding tax, tax ID, branch code, address master, fiscal periods |
| [prisma.md](references/prisma.md) | Prisma schema, `prisma migrate`, PrismaClient, `$transaction`, raw-SQL approval rule, PostGIS, seeding |
| [drizzle.md](references/drizzle.md) | Drizzle schemas, `drizzle-kit` migrations, `db.query` / SQL-like builder, relations, type inference |
| [eloquent.md](references/eloquent.md) | Eloquent models, casts, relationships, scopes, observers, soft deletes, migrations, factories, N+1 |
| [sqlalchemy.md](references/sqlalchemy.md) | SQLAlchemy 2.0 models, loader strategies, AsyncSession, Alembic revisions, FastAPI `Depends` repositories |
