Read when the project has drizzle.config.* or a "drizzle-orm" dependency.

# Drizzle ORM

Detect version: `drizzle-orm` and `drizzle-kit` in `package.json` (0.x; APIs still change, e.g. config shape and table-extra callback). Docs: `https://orm.drizzle.team`. Check the installed version's docs for `drizzle()` client init and `drizzle.config.ts` options.

## Layout (project convention)

`packages/db/`: `drizzle.config.ts`, `drizzle/migrations/` (generated SQL + meta), `src/schema/` (one file per feature: table + relations; `index.ts` re-exports all), `src/client.ts` (drizzle instance + pool), `src/repositories/` (infrastructure).

## Migrations (data-loss safeguards)

- Use `drizzle-kit generate` + `drizzle-kit migrate`. **ห้ามใช้ `push` กับ production**: it skips migration history and has no verifiable rollback. `push` is for prototype/dev only.
- Additive-first: new columns/tables nullable first; backfill; then NOT NULL / drop in separate migrations.
- Destructive changes (drop/rename) go in separate migrations, state the risk, and get explicit approval first. Drizzle does not generate down migrations; prepare rollback SQL yourself.
- Always review the generated SQL (renames are often generated as drop + add, which loses data). Test the up path on local/staging before production. Name migrations (`--name`). Never edit applied migration files.
- `strict: true` in config prompts before data-loss statements; keep it on.

## Rules and pitfalls

- Pass `{ schema }` to `drizzle()` or `db.query.*` (relational API) is unavailable.
- `relations()` is query-API metadata only; it creates no FK. Real FKs come from `.references()`. Missing `relations()` makes `with:` fail at type level.
- `numeric`/`decimal` return strings; do not coerce to float for money. Use `timestamp(..., { withTimezone: true })`; `$onUpdate` runs only through Drizzle updates.
- New primary keys: ULID via `$defaultFn(() => ulid())` unless an external contract requires otherwise (repo convention).
- Declare `index()` for FKs and frequently filtered columns (FKs are not auto-indexed in Postgres).
- `db.query.*` for nested typed reads; `db.select()` for aggregates, custom joins, partial selects. Always `.where()` on update/delete; an unconditioned call affects every row.
- Use `sql` template with parameters only; never string-concatenate user input into `sql.raw`.
- Transactions (`db.transaction(async tx => ...)`) are orchestrated from the Application layer via repository/unit of work; use `tx`, not `db`, inside; a throw rolls back. Atomic counters via `sql\`${col} - ${n}\``.
- Types: `$inferSelect` / `$inferInsert` are infrastructure boundary types; map to domain entities. Do not leak Drizzle row types into application/domain.
- Repositories live in infrastructure, implement ports owned by application/domain, and map to domain entities before returning.
