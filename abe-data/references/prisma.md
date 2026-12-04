Read when the project has prisma/schema.prisma or a "@prisma/client" dependency.

# Prisma

Detect version: `prisma` / `@prisma/client` in `package.json`; check `generator` block in `schema.prisma` (`prisma-client-js` vs newer `prisma-client` with explicit `output`). Major versions changed client generation, driver adapters, and config (`prisma.config.ts`). Docs: `https://www.prisma.io/docs`; read the upgrade guide for the installed major.

## Layout (project convention)

`packages/db/prisma/` (`schema.prisma`, `migrations/`, `seed.ts`); repository services under `src/lib/[model]/` wrapping a Prisma service (NestJS: injectable `PrismaService`). Use the repo's own script names (`prisma:generate`, `prisma:migrate:dev`, `prisma:migrate`, `prisma:seed`).

## Migrations (data-loss safeguards)

- Dev: `prisma migrate dev --name descriptive_name`. Production/CI: `prisma migrate deploy` only. Never `migrate dev`, `migrate reset`, or `db push` against production or shared DBs (reset drops data; `db push` skips history).
- Review generated SQL before committing; renames come out as drop + create (data loss), so edit the SQL to `ALTER ... RENAME`. Use `--create-only` to edit before applying.
- Additive-first: nullable column, backfill, then NOT NULL / drop in separate migrations. Destructive changes need explicit approval.
- Run `prisma generate` after schema changes and in CI/build before typecheck.
- Never edit applied migrations; fix forward with a new one.

## Rules and pitfalls

- `@@map` / `@map` for explicit table and column names; `@@index` for FKs (not auto-indexed on Postgres) and frequently filtered fields. `Decimal` for money, never `Float`.
- N+1: use `include`/`select` (or `relationLoadStrategy: 'join'` where supported) instead of per-row queries. Prefer `select` to avoid over-fetching sensitive fields.
- Pagination: cursor for large sets; always cap `take`.
- `update`/`delete` need a unique `where`; use `updateMany`/`deleteMany` knowingly (an empty `where` hits every row).
- `$transaction([...])` (batch) for independent writes; interactive `$transaction(async tx => ...)` when logic depends on prior results (set `timeout`; use `tx`, not the outer client).
- Raw SQL: only tagged-template `$queryRaw` / `$executeRaw` (parameterized). `$queryRawUnsafe`/`$executeRawUnsafe` with user input is SQL injection. PostGIS columns use `Unsupported(...)` and are only reachable via raw SQL.
- One PrismaClient per process (singleton / DI); new instances per request or per hot reload exhaust connections. In serverless use a pooled connection string.
- Seeds must be idempotent (`upsert`). Validate input in the application layer before DB operations.
- Do not return Prisma model types across layers; map to domain entities / DTOs.
