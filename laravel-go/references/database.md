# Database

Built on `database/sql`. PostgreSQL, MySQL, MariaDB, SQLite. Raw SQL, the query builder and models all find the database through the ctx you pass, and join any transaction that ctx is in. Schema changes: migrations.

## Configuration

`DATABASE_URL` scheme picks the driver: `postgres://`, `mysql://`, `mariadb://`, `sqlite:`. Use `mariadb://` for MariaDB so the builder writes SQL MariaDB accepts.

List drivers in `Options.Drivers` (only listed drivers compile in):

| Package | Driver | Databases |
|---|---|---|
| `db/postgres` | `postgres.Driver` | PostgreSQL (new apps) |
| `db/mysql` | `mysql.Driver` | MySQL, MariaDB |
| `db/sqlite` | `sqlite.Driver` | SQLite (pure Go, no C compiler) |

A scheme no listed driver handles stops startup; the error names the driver to add.

- **SQLite:** `sqlite:storage/database.sqlite` is relative to the base path; `sqlite:///abs/path` is absolute. File created on first use if its directory exists. Foreign keys turned on.
- **Named connections:** `cfg.Database.Connections` map of `config.Connection{URL, MaxConnections, ...}` in `configure` (see [configuration.md](configuration.md)). Empty URL: every query on it fails saying so.
- **`DB_CONNECTION`** makes a named connection the default. Tests ignore it (`RefreshDatabase` names the test DB after `DATABASE_URL`); run tests elsewhere with `DATABASE_URL=... go test ./...`.
- **Pool:** 10 per connection. `DB_MAX_CONNECTIONS` (default connection) / `MaxConnections` (named). Keep the total across all app copies under the server limit. Connections open lazily, so an unreachable DB doesn't block startup.
- **`Init`:** per-connection session statements on `cfg.Database.Init` or `config.Connection` (e.g. `set search_path to app, public`, SQLite `PRAGMA`).
- **Time precision:** default 6 digits (microseconds). Laravel truncates `time.Time` before writing, never rounds forward. `DB_TIME_PRECISION=0..6`, or `TimePrecision` (`time.Microsecond`..`time.Second`) on named connections. A migration's `.Precision(n)` must be >= the connection's, or the DB rounds. Changing it later: migrate columns with `.Precision(n).Change()`.
- **Driver options** go in the URL query: Postgres `sslmode`, `connect_timeout`; MySQL `tls`, `timeout`. Percent-encode special chars in passwords (`p@ss` → `p%40ss`).

## Running queries

`db.Select[T]`, `db.SelectOne[T]`, `db.Exec`. Write `?` for values; each binds as a parameter, so values can't inject SQL. On Postgres, `?` becomes `$1`, `$2` (seen in errors and logs).

First arg is a ctx carrying the app: pass `r` in handlers (query stops when the request ends), the received `ctx` elsewhere. Code under handlers takes `context.Context`; inside a transaction its queries join it.

```go
user, err := db.SelectOne[userSummary](r, "select id, name from users where id = ?", id)
emails, err := db.Select[string](ctx, "select email from users where name like ?", "T%")
count, err := db.SelectOne[int64](ctx, "select count(*) from users")
```

- `Select` with no rows: empty slice. `SelectOne` with no row: `*db.NotFoundError` → 404.
- `db.SelectInto` / `db.SelectOneInto` take a pointer destination.
- `db.SelectSets(ctx, []any{&users, &orders}, "call customer_summary(?)", 42)` for MySQL/MariaDB multi-result procedures.
- `Exec` returns `sql.Result`; `RowsAffected()` counts changed rows.
- `db.Unprepared(ctx, sql)` runs semicolon-separated statements without binding.

> **SECURITY:** Never interpolate user input into `db.Unprepared`. It sends SQL with no parameter binding.

### Binding

- Values: string, number, `bool`, `time.Time`, `[]byte`, or pointers to them. A `nil` pointer binds `NULL`.
- `db.In(slice)` expands to one `?` per item: `where role in (?)`. Empty slice errors without running (`in ()` is invalid), so check input lists first. A slice without `db.In` binds as one value; most drivers refuse it.
- Bulk insert: `db.Exec(ctx, "insert into users (name, email) values ?", db.Rows(users, "name", "email"))`. Items are structs or `db.Values`. Put the `?` right after `values`, no parentheses. Parameter limit: 65,535 (Postgres, MySQL), 32,766 (SQLite); chunk larger slices.

## Mapping rows to structs

- Field → snake_case column: `CreatedAt` → `created_at`, `UserID` → `user_id`. `db:"col"` renames, `db:"-"` skips.
- Nullable column → pointer field (`nil` = `NULL`). `NULL` into a non-pointer field errors.
- Gotcha: `GitHubLogin` reads `git_hub_login` unless tagged `db:"github_login"`.
- `db` and `json` tags are separate; JSON-returned structs need both.
- Extra columns are ignored. When a model or builder query reads every column, a field with no column errors (`db: subscribers has no column git_hub_login for Subscriber.GitHubLogin`); tag non-columns `db:"-"`.
- Embedded structs (e.g. shared `Timestamps`) map as if declared on the outer struct.

## Returning inserted IDs

- Builder `InsertGetID`: every database.
- Raw SQL, Postgres/SQLite/MariaDB: `db.SelectOne[int64](ctx, "insert ... returning id", ...)`.
- MySQL has no `returning`: `Exec`, then `result.LastInsertId()` (MySQL, MariaDB, SQLite).
- Whole rows back: builder `InsertReturning`, `UpdateReturning`, `DeleteReturning` on Postgres and SQLite; MariaDB for inserts and deletes only.

## Types

- **JSON:** `db.JSON[T]` field; value in `.V` (like `sql.Null`). Wrap with `db.NewJSON(v)`, bind like any value. Nullable: `*db.JSON[T]`. Encodes to JSON as the inner value, not `{"V":...}`.
- **Custom:** implement `driver.Valuer` (`Value`) and `sql.Scanner` (`Scan`). `Scan` must accept both `string` and `[]byte`, since drivers differ.
- **Enums:** a string type with constants binds and scans as its string; no methods needed.
- **UUID / IP:** `uuid.UUID` and `netip.Addr` are written and read as text on every DB. Any type with `MarshalText`/`UnmarshalText` (not string, number, bool, or a `Value`/`Scan` type) is stored as text too. Nullable: pointer.
- **Dates and times:**

| Go type | Holds | PostgreSQL | MySQL | SQLite |
|---|---|---|---|---|
| `date.Date` | Calendar date | `date` | `DATE` | Text |
| `time.Time` | A moment | `timestamptz`/`timestamp` | `TIMESTAMP`/`DATETIME` | Text |

Every `time.Time` is written and read in UTC.

- **Decimals:** `numeric.Decimal` for money, never `float64`. `Add`/`Sub`/`Mul` exact; `Div`/`Round` round half away from zero. Compare with `Cmp`/`Equal`, not `==` (`1.5` vs `1.50`). Encodes to JSON as a string. Parse with `numeric.Parse`/`numeric.MustParse`, not floats. Column: `table.Decimal`. SQLite stores decimal fractions as floats (~15 digits), so use a text column there for higher precision. Nullable: `*numeric.Decimal`.

## Streaming

```go
for s, err := range db.Cursor[Subscriber](ctx, "select * from subscribers order by id") { ... }
```

The cursor holds a pool connection until the loop ends; keep slow work out. To update rows as you go, use the builder's `LazyByID`.

## Errors

- Failed queries return `*db.QueryError` → `web.Fail` gives 500 and reports it. Message has the DB error and SQL, never bound values.
- `db.IsNotFound(err)` matches `*db.NotFoundError` and `sql.ErrNoRows`.
- `db.IsUniqueViolation(err)` → answer `web.Invalid("email", "That email address is already subscribed.")` instead of 500.
- `db.FailureOf(err)` classifies across all four databases:

| Failure | Meaning |
|---|---|
| `db.UniqueViolation` | Unique/primary key violation |
| `db.ForeignKeyViolation` | Foreign key violation |
| `db.CheckViolation` | Check constraint violation |
| `db.Deadlock`, `db.LockTimeout` | Tx cancelled by the DB, or lock wait gave up |
| `db.ConnectionFailure`, `db.MissingDatabase` | Can't connect, or DB doesn't exist |
| `db.LostConnection` | Dropped, restarted, or failed-over primary refusing writes |
| `db.InvalidValue` | Value the column type can't hold |

See [errors.md](errors.md).

## Transactions

```go
return db.Transaction(ctx, func(ctx context.Context) error {
	_, err := db.Exec(ctx, "update accounts set balance = balance - ? where id = ?", amount, from)
	...
})
```

- Commits on `nil`; rolls back on error or panic. Returns the function's error unchanged (404s and `errors.Is` still work).
- Always query with the **inner** `ctx`. `db.TransactionValue` / `db.TransactionValueWithAttempts` return a value.
- Joins the tx: raw queries, builder, model writes and hooks, factories, `Unique`/`Exists` rules ([validation.md](validation.md)), database cache writes on the same DB ([cache.md](cache.md)), any function you pass the ctx.
- Nested `db.Transaction` = savepoint. Inner failure rolls back only its writes.
- Gotchas:
  - Your own goroutine querying after `Transaction` returns gets `db.ErrTransactionEnded`. Wait inside the function, or give it `db.Outside(ctx)`.
  - `db.Outside(ctx)` runs queries outside the tx: use it for writes that must survive a rollback (e.g. failed payment log). SQLite allows one writer at a time, so do those writes before or after the tx.
  - A query inside a `db.Cursor` loop gets `db.ErrCursorOpen`. `Select` first.
  - MySQL/MariaDB commit implicitly on DDL; keep schema changes out of transactions.
- **Deadlocks:** `db.TransactionWithAttempts(ctx, 3, fn)` reruns only on deadlock or lock wait timeout. Keep unrepeatable side effects out; use `AfterCommit`.
- **After commit:** `db.AfterCommit(ctx, fn)` from anywhere in a tx.
  - No tx: runs now.
  - Rollback: discarded.
  - Savepoint: waits for the outermost commit.
  - A failure is reported as `*db.AfterCommitError`; `Transaction` returns `nil` and later held functions skip.
  - In memory only, lost if the process stops. Durable work: queued jobs ([queues.md](queues.md)). Jobs and events dispatched with a tx ctx wait for commit automatically ([events.md](events.md)).
- **Manual:** `tx, err := db.From(ctx).Begin(ctx)`; `defer tx.Rollback(ctx)` (no-op after commit); `tx.Commit(ctx)`. `tx.Begin` = savepoint. Builder and models join only with `tx.Context(ctx)`.
- **Concurrency inside a tx:** one connection, so queries take turns. Give each goroutine `db.Concurrent(ctx)`; `task.Run` etc. do it for you ([tasks.md](tasks.md)). A goroutine without it gets `db.ErrSavepointOpen` while another's nested tx is open. Inside a nested tx, query with the inner function's `ctx`.

## More than one database

- `db.Connection(ctx, "reporting")` returns a ctx whose raw SQL, builder, models and transactions run there. Unknown name panics, listing valid ones.
- Migrations on a named connection: `migrate --database`.
- Raw SQL isn't translated. Branch on `db.From(ctx).Dialect()`: `db.Postgres`, `db.MySQL`, `db.MariaDB`, `db.SQLite` (e.g. `ilike` on Postgres, where `like` is case-sensitive).
- Runtime DBs (per-tenant URLs): `conn, err := db.Open(db.Config{URL: ..., MaxConnections: 5}, postgres.Driver)`, then `conn.Context(ctx)`. A `*db.DB` is a pool; connects on first query. Open once, reuse (e.g. a map in [services.md](services.md) behind a mutex); never per request. `Close` when done.

## Read and write connections

```ini
DATABASE_URL=postgres://app:secret@primary.internal/app
DB_READ_HOSTS=replica-1.internal,postgres://reader:secret@replica-2.internal/app
DB_WRITE_URL=postgres://app:secret@writer.db.internal/app
DB_STICKY=true
```

- Host-only replicas reuse `DATABASE_URL` credentials, DB and options (port defaults to its port). Full URLs are used as written. Random replica per select.
- `DB_WRITE_URL`: writes and transactions go there. All URLs on a connection must share a driver.
- Named connections: `WriteURL`, `ReadHosts`, `Sticky` on `config.Connection`.
- Selects outside a tx go to a replica, except `LockForUpdate`/`SharedLock`. All other statements and every tx query use the primary.
- `DB_STICKY=true`: after a request, job or command writes, its later reads use the primary.
- One query on the primary: `db.Table("posts").On(db.Writer(r)).Find[models.Post](r, id)`. Rest of the request: `db.ReadFromWriter(r)`.
- Across requests: `m.Web.Append(middleware.PreventStaleDatabaseReads{})`. For 2s after a write to the default connection, the same session reads from its primary. `Window: 5 * time.Second` to extend. Must run after the session starts, on both writing and reading routes ([middleware.md](middleware.md)).

## Logging and listening

- `LOG_LEVEL=debug` logs each query's SQL and `duration_ms`, without values, with the request ID ([observability.md](observability.md)).
- `Options.QueryListener: func(ctx, q db.ExecutedQuery)` runs after every successful query on every connection, including begin/commit/rollback/savepoints. Fields: `SQL` (placeholders, no values), `Duration`, `Dialect`, `Connection`. Runs before the query returns: keep it fast. For `db.Open` pools, set `db.Config.Listener`.

## Using database/sql directly

- `*db.DB` has `ExecContext`, `QueryContext`, `QueryRowContext`, `PrepareContext`, so it fits sqlc: `queries.New(db.From(r)).FindPost(r, id)`. Inside `db.Transaction`, `db.From` is the tx.
- SQL goes to the driver as written: `$1` on Postgres, `?` on MySQL/SQLite.
- Missing row is `sql.ErrNoRows`, not `*db.NotFoundError`; map it to `web.Abort(http.StatusNotFound)` yourself.
- `Pool()` returns the underlying `*sql.DB`. It skips query listeners and never joins a transaction.

## Testing

New apps pass `laraveltest.RefreshDatabase` in `tests/tests.go`: each test gets a DB beside yours (e.g. `laravel_test_1`) built by migrations, inside a transaction rolled back at the end. Requests and `client.Context()` code run in it.
