# Migrations

Each migration is a Go function in `database/migrations` that changes the schema with the [schema builder](schema.md) or SQL. Laravel records each run migration in a `migrations` table, so `migrate` runs only the new ones. Migrations compile into the binary, so a server runs them without source files.

## Generating

```shell
laravel make:migration create_posts_table
laravel make:migration add_featured_flag --table=posts
```

- The file name starts with the current UTC time. The command also appends the migration to `All` in `database/migrations/migrations.go`.
- `create_posts_table` or `create_posts` starts a new `posts` table with `id` and timestamps.
- `add_slug_to_posts_table` starts an empty `schema.Alter` of `posts`. The table is the word after the final `_to_`, `_from_` or `_in_`.
- No table in the name gives an empty migration. Name it with `--create=posts` or `--table=posts`.

## Structure

```go
func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.String("title")
		table.Timestamps()
	})
}
```

- The function is named after the migration (`create_posts_table` becomes `createPostsTable`). It takes a context, returns an error, and runs once per database.
- Migrations may also query with `db.Exec`, the query builder or models, for example to backfill a column.
- Each migration and its `migrations` row run in one transaction, carried by `ctx`. Schema calls, queries and model writes made with `ctx` join it.
- PG and SQLite roll back a failed migration cleanly.
- MySQL and MariaDB commit on any statement that changes a table, so a failure can leave earlier statements applied. Keep each table change in its own migration there.

### Framework tables

Pass a driver's helper directly as `Run`:

```go
var All = []db.Migration{
	{Name: "0001_01_01_000001_create_cache_table", Run: cache.CreateTables},
	{Name: "0001_01_01_000002_create_jobs_table", Run: queue.CreateTables},
}
```

| Helper | Creates |
|---|---|
| `cache.CreateTables` | `cache`, `cache_locks` ([cache.md](cache.md)) |
| `feature.CreateTable` | `features` ([features.md](features.md)) |
| `queue.CreateTables` | `jobs`, `failed_jobs`, `job_batches`, `job_batch_jobs` ([queues.md](queues.md)) |
| `session.CreateTable` | `sessions` ([state.md](state.md)) |
| `workflow.CreateTables` | Five `workflow_*` tables ([workflows.md](workflows.md)) |

To customize one later, write a new forward migration.

## Forward only

- There is no `down` function and no rollback command. To undo a change in a live app, write a new migration (for example, one that drops the column).
- Laravel tracks each migration by its `Name` in `All`, which is the file name without `.go`.
- Never edit or rename a migration that has run in a shared or production environment. An edited one won't run again, and a renamed one runs a second time.
- Locally, before deploying, you may edit a migration and run `migrate:fresh`.

## Without a transaction

Set `NoTransaction: true` on the entry for statements that can't run in a transaction (like a PG `Online` index build) or backfills that commit in batches.

- `ctx` then carries the pool, and each statement commits at once.
- The migration is recorded only when the function returns `nil`. A failure leaves earlier statements applied, and the next `migrate` reruns the whole function.
- Write it to be safe to run twice, for example with `drop index concurrently if exists ...` first.

## Several databases

The schema builder is portable, but `db.Exec` SQL is sent as written. Switch on `db.From(ctx).Dialect()` (`db.Postgres`, `db.SQLite`, `db.MySQL`, `db.MariaDB`) for engine-specific SQL. See [database.md](database.md).

## Running

```shell
laravel migrate
```

- Creates the `migrations` table on first run, then runs pending migrations in name order.
- On failure it stops and prints the DB error with the SQL. Earlier migrations stay applied. Fix it and run again.
- A missing PG/MySQL/MariaDB database: `migrate` and `migrate:fresh` offer to create it, or `--force` creates it without asking. The URL's user needs permission. SQLite creates its file if the directory exists.

### `migrate:status`

- Lists each migration with its batch. One `migrate` run shares one batch number.
- `pending, out of order`: older than one already run (like a merged branch). It still runs.
- `ran, not registered`: the DB ran it but `All` no longer lists it (renamed or deleted).
- Warns about files in `database/migrations` that `All` doesn't list. `migrate` won't run those.

### `migrate:fresh`

Drops every table and view, then runs all migrations. On PG it also drops functions, procedures, custom types, domains and sequences on the search path, and keeps extensions.

> **Warning:** it drops tables no migration created. Never run it on a database another app shares.

`--seed` runs the seeders afterwards, and `--seeder=posts` runs one. See [seeding.md](seeding.md).

### Connections

`--database reporting` works on `migrate`, `migrate:fresh` and `migrate:status`. The migration's `ctx` carries that connection, and each connection keeps its own `migrations` table.

### Production

- `migrate` and `migrate:fresh` prompt when `APP_ENV` is `production` or unset. Without `--force`, a deploy script with no terminal fails.
- On a server, run the binary: `./app migrate --force`.
- Run it from one server or deploy step. If two run at once, a DB lock still runs each migration only once.
- Laravel Cloud: put `./app migrate --force` in deploy commands; Cloud runs them once per deploy. See [deployment.md](deployment.md).

## Registering

```go
// database/migrations/migrations.go
var All = []db.Migration{
	{Name: "2026_11_10_120000_create_posts_table", Run: createPostsTable},
	{Name: "2026_11_10_160000_index_posts_slug", Run: indexPostsSlug, NoTransaction: true},
}
```

- Go can't discover functions at run time, so `All` lists them. Pass it as `Options.Migrations` in `bootstrap/app.go`.
- `migrate` runs them in name order, whatever the list order. Duplicate names make `migrate` refuse to run.
- Packages add theirs with `app.Migrations(migrations.All...)` in `Register`. They run with the app's, in name order. See [packages.md](packages.md).

## Squashing

```shell
laravel schema:dump
laravel schema:dump --prune
```

- Writes the schema and `migrations` rows to `database/schema/<connection>-schema.sql` (`default-schema.sql` for the default connection).
- Flags: `--database`, `--path`, `--without-migration-data`. `--prune` deletes migration files (keeps `migrations.go` and `_test.go`) and empties `All`.
- `migrate` on an empty `migrations` table loads the schema file first, then runs migrations added since. `migrate:status` sums squashed ones on one line.
- New apps embed the dumps: `Schema: schema.Dumps` in `laravel.Options`. Rebuild the binary after dumping. With no embedded dump, Laravel reads the file from disk.
- `migrate`/`migrate:fresh` take `--schema-path` for a specific file and `--schema-only` to skip pending migrations.
- Commit the schema file.
- Tests on another driver (like SQLite while developing on PG):
  1. Add a `testing` connection in `configure`.
  2. Set `DB_CONNECTION=testing` in `.env.testing`.
  3. Run `schema:dump`, then `migrate --database=testing`, then `schema:dump --database=testing --prune`.

> **Warning:** dumping and loading use the DB's CLI client (`pg_dump`/`psql`, `mysqldump`/`mysql`, `sqlite3`). Install it on every machine that dumps or loads, including CI and production. In-memory SQLite test DBs load the file without the client.

## Testing

`laraveltest.RefreshDatabase` migrates the test database for you. It keeps it between runs and rebuilds it from the schema file and migrations whenever code or the schema file changes.
