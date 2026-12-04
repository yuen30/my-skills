Read when the project has prisma/schema.prisma or a "@prisma/client" dependency.

# Prisma

Detect version: `prisma` / `@prisma/client` in `package.json`; check `generator` block in `schema.prisma` (`prisma-client-js` vs newer `prisma-client` with explicit `output`). Major versions changed client generation, driver adapters, and config (`prisma.config.ts`). Docs: `https://www.prisma.io/docs`; read the upgrade guide for the installed major.

## Migrations (data-loss safeguards)

- Production/CI: `prisma migrate deploy` only. Never `migrate dev`, `migrate reset`, or `db push` against production or shared DBs (reset drops data; `db push` skips history).
- Renames come out as drop + create (data loss): use `@map`/`@@map` to keep the existing column/table name, or use `--create-only` and ask the user before hand-editing SQL (raw SQL needs approval, see SKILL.md).
- Run `prisma generate` after schema changes and in CI/build before typecheck.

## Rules and pitfalls

- `@@map` / `@map` for explicit table and column names; `@@index` for FKs (not auto-indexed on Postgres) and frequently filtered fields. `Decimal` for money, never `Float`.
- N+1: use `include`/`select` (or `relationLoadStrategy: 'join'` where supported) instead of per-row queries. Prefer `select` to avoid over-fetching sensitive fields.
- Pagination: cursor for large sets; always cap `take`.
- `update`/`delete` need a unique `where`; use `updateMany`/`deleteMany` knowingly (an empty `where` hits every row).
- `$transaction([...])` (batch) for independent writes; interactive `$transaction(async tx => ...)` when logic depends on prior results (set `timeout`; use `tx`, not the outer client).
- Raw SQL needs user approval (see SKILL.md). If approved, only tagged-template `$queryRaw` / `$executeRaw` (parameterized). `$queryRawUnsafe`/`$executeRawUnsafe` with user input is SQL injection. PostGIS columns use `Unsupported(...)` and are only reachable via raw SQL, so they need approval too.
- One PrismaClient per process (singleton / DI); new instances per request or per hot reload exhaust connections. In serverless use a pooled connection string.
- Seeds must be idempotent (`upsert`). Validate input in the application layer before DB operations.
- Do not return Prisma model types across layers; map to domain entities / DTOs.
