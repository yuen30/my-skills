# Query Builder

`db.Table("posts")` returns a `*db.Query`. Every clause method returns a new query and leaves the original unchanged, so you can store, pass and reuse queries. Nothing runs until you call a method that takes a ctx (`Get`, `Count`, `Update`, ...). Pass `r` in handlers and the received `ctx` elsewhere. The query uses the ctx's database, connection and any open transaction. Models build on this builder, so these reads, updates and deletes also work in model queries. Raw SQL, mapping and transactions are covered in [database.md](database.md).

```go
published := db.Table("posts").WhereNotNull("published_at")
total, err := published.Count(ctx)
posts, err := published.OrderByDesc("votes").Limit(20).Get[Post](ctx)
```

## Retrieving

| Method | Returns |
|---|---|
| `Get[T](ctx)` | `[]T` |
| `First[T](ctx)` | First row. No row → `*db.NotFoundError` |
| `Find[T](ctx, id)` | Row with `id` column = id. No row → `*db.NotFoundError` |
| `Sole[T](ctx)` | The only row. None → `*db.NotFoundError`; several → `*db.MultipleRowsError` |
| `Value[V](ctx, col)` | One column of the first row. No row → `*db.NotFoundError` |
| `Pluck[V](ctx, col)` | One column of every row, `[]V` |
| `Exists(ctx)` | bool |

- Read nullable columns into pointers (`Value[*string]`).
- `GetInto`/`FirstInto`/`FindInto`/`SoleInto` scan into an existing pointer.
- `*db.NotFoundError` renders as 404 through `web.Fail`, so handlers need no extra check.
- Pass `Find` an int from `r.PathInt`, not the string from `r.PathValue`. Postgres rejects text like `hello` for an int column, which gives a 500 instead of a 404.

## Aggregates

- `Count(ctx)` and `CountDistinct(ctx, col)` return `int`.
- `Sum[T]`/`Avg[T]`/`Min[T]`/`Max[T](ctx, col)`.
- With no rows, `Sum` returns 0, but `Avg`/`Min`/`Max` read NULL. Use a pointer type (`Max[*int64]`) when no rows may match.
- Sum `decimal` columns into `numeric.Decimal` so float rounding doesn't lose digits.

## Chunking and streaming

- `ChunkByID[T](ctx, size, "id")` iterates pages ordered by an int key. Each page starts after the last key, so the loop may update or delete rows. `ChunkByIDDesc` walks downward.
- `LazyByID`/`LazyByIDDesc` take the same args. They yield one row at a time while still querying a page at a time.
- `Chunk(ctx, size)` uses limit/offset. It needs `OrderBy`, and the loop must not change which rows match.
- `Cursor` streams one query and holds its connection until the loop ends. Inside a tx, a query in the loop fails with `db.ErrCursorOpen`, so `Get` first if you need to write.

## Select

- `Select("id", "users.name as author")` adds columns; each call appends. `Distinct()` returns unique rows.
- Every name is quoted, so `Select("count(*)")` means a column literally named `count(*)`. Use `SelectRaw("sum(total) as lifetime_total")` for expressions.

> **Security:** quoting stops injection, but a user-supplied column name can still expose or sort by columns users shouldn't see. Check column names from requests against an explicit allowlist.

## Conditions

| Helper | Or | Operator |
|---|---|---|
| `WhereEq` | `OrWhereEq` | `=` |
| `WhereNe` | `OrWhereNe` | `<>`, `!=` |
| `WhereLt` / `WhereLe` | `OrWhereLt` / `OrWhereLe` | `<` / `<=` |
| `WhereGt` / `WhereGe` | `OrWhereGt` / `OrWhereGe` | `>` / `>=` |
| `Where(col, "like", v)` | `OrWhere` | `like`, `not like` |

- `Where(col, op, v)` takes the operator explicitly. Any other operator fails at run time, so an operator from a variable can't inject SQL.
- Values are always bound. Compare two columns with `WhereColumn("updated_at", ">", "created_at")`.
- `like` ignores case on MySQL/SQLite but not on Postgres. `WhereLike(col, pattern, caseSensitive)` behaves the same everywhere. Variants: `WhereNotLike`, `OrWhereLike`, `OrWhereNotLike`.
- `WhereNull` / `WhereNotNull`. `Where(col, "=", nil)` also writes `is null`.
- `Where("team_id", "<>", 2)` drops NULL rows. `WhereDistinctFrom` keeps them; `WhereNotDistinctFrom` is equality where NULL matches NULL.
- Use `WhereRaw("email ~* ?", pattern)` for vendor operators.

### Grouping

`and` binds tighter than `or`: `Where(a).OrWhere(b).Where(c)` means `a or (b and c)`. Wrap conditions in parentheses with `WhereGroup(func(q *db.Query) *db.Query {...})`; `OrWhereGroup` joins the group with `or`. Put any `OrWhere` inside a group, so conditions a shared function adds later still apply to every row.

### Lists, ranges, subqueries

- `WhereIn(col, slice)` / `WhereNotIn`. An empty slice matches no rows with `WhereIn` and every row with `WhereNotIn`.
- `WhereBetween(col, lo, hi)` is inclusive.
- Pass a query (built with `db.Table`, without a run method) to `WhereIn`/`WhereNotIn`, or as the value of `Where` for a single-value subquery.
- `WhereSub(sub, "=", "Pro")` puts the subquery on the left. Refer to outer columns with `WhereColumn("plans.id", "=", "users.plan_id")`.
- `SelectSub(sub, "posts_count")` selects a subquery as a column. `OrderBySub`/`OrderBySubDesc` sort by one.
- `WhereExists(sub)` / `WhereNotExists(sub)`.

### JSON columns

- Use `->` for a key and `[n]` for an array index: `WhereEq("options->languages[0]", "en")`. Paths work in `Where`, `WhereIn`, `WhereNull`, `Select`, `OrderBy`, `GroupBy` and aggregates.
- Match the JSON type: a number for a number, a string for a string. On SQLite, `"3"` won't match `3`.
- `WhereJSONContains(path, v or slice)` / `WhereJSONDoesntContain`. `WhereJSONContainsKey` matches even when the value is `null`; `WhereJSONDoesntContainKey` is the opposite. `WhereJSONLength(path, op, n)` compares array length.
- Alias a selected path to scan it into a field: `Select("options->language as language")`.

### Dates

- `WhereDate`/`WhereTime` take text or `time.Time`; `WhereYear`/`WhereMonth`/`WhereDay` also exist. These wrap the column in a function, which skips indexes. On large tables, use `WhereBetween(col, start, end)` instead.
- `WherePast`/`WhereFuture` compare with now. `WhereToday`/`WhereBeforeToday`/`WhereAfterToday` compare dates. Inclusive variants: `WhereNowOrPast`, `WhereNowOrFuture`, `WhereTodayOrBefore`, `WhereTodayOrAfter`. NULL never matches any of them.
- These read Laravel's clock in UTC from the ctx. For "today" in a user's timezone, query a range: `start := date.TodayIn(ctx, loc).In(loc)`, then `WhereGe(col, start).WhereLt(col, start.AddDate(0, 0, 1))`.

### Full-text search

Supported on Postgres, MySQL and MariaDB. Match on words, not substrings.

```go
search := db.FullText{Columns: []string{"title", "body"}, Terms: q}
db.Table("posts").WhereFullText(search).OrderByRelevance(search).Limit(10)
```

- `WhereFullText` doesn't sort. Add `OrderByRelevance` to rank the results.
- Needs a full-text index on exactly those columns. Create it in a migration with `table.FullText("title", "body")`.
- `Language` sets Postgres's text search configuration; the default is `english`.

| `Mode` | DB | Behaviour |
|---|---|---|
| `db.NaturalLanguage` | all three | Default. Postgres needs every word; MySQL/MariaDB match any word |
| `db.WebSearch` | Postgres | Quotes, `or`, `-exclude` |
| `db.Phrase` | Postgres | Adjacent words, in order |
| `db.Boolean` | MySQL, MariaDB | `+required -excluded prefix*` |
| `db.Expanded` | MySQL, MariaDB | Query expansion |

- A mode the DB doesn't support fails at run time. Postgres stems words ("running" finds "run"); MySQL doesn't, so use `run*` in Boolean mode.
- MySQL/MariaDB can't search uncommitted rows, and test rows never commit. Insert searched rows through a seeder with `laraveltest.SeedOnce`.

> **Security:** `db.Boolean` throws a syntax error on ordinary input like `taylor@example.com` or `C++`. Use it only for terms your app writes. For search-box text, use the default mode on MySQL, or `db.WebSearch` on Postgres.

### Vector similarity

Requires Postgres with pgvector, or MariaDB 11.7+. Create the column with `table.Vector`. Store with `db.Vector(embedding)`, which is a `[]float32`.

- `WhereVectorSimilarTo(col, embedding, minSimilarity)` filters to similarity ≥ min (0–1) and orders closest first.
- `OrderByVectorDistance(col, emb)` with `Limit` returns the nearest rows regardless of similarity.
- The query embedding must have the same dimensions as the column. Stored vectors scan into a `db.Vector` field.

## Ordering, grouping, limits

- `OrderBy`/`OrderByDesc` can be chained. `Latest(col)`/`Oldest(col)` sort by a date column. Sort on non-nullable columns, because databases disagree on where NULL goes.
- `InOrderOf("status", "escalated", "open", "pending")` uses your custom order; values not in the list come last. `InRandomOrder()` shuffles. `Reorder()` clears earlier orderings.
- For a sort direction from the request: `dir, err := db.ParseDirection(s)` accepts asc/desc in any case. Anything else is an error that renders as 400. Then call `OrderByDirection(col, dir)`.
- `GroupBy` + `Having("count(*)", ">", 10)`. Repeat the aggregate expression instead of its alias, because Postgres rejects aliases in `having`. Also `OrHaving`, `HavingRaw`.
- `Limit`, `Offset`, and `ForPage(page, perPage)` (1-based). `Limit(3).LimitPer("post_id")` limits rows per group.
- `Paginate` builds pages and links; see [pagination.md](pagination.md).

## Composing

- `When(cond, func(q *db.Query) *db.Query {...})` applies clauses only when `cond` is true, e.g. optional request filters.
- `Scope(fn)` applies a shared `func(*db.Query) *db.Query`.

## Joins and unions

- `Join`/`LeftJoin`/`RightJoin("users as u", "u.id", "=", "o.user_id")`. Qualify columns with their table. Scan left-join columns into pointer fields, since they're NULL when nothing matches.
- `JoinOn`/`LeftJoinOn`/`RightJoinOn(table, func(q) q)` take multiple conditions: `WhereColumn` for columns, `Where*` for values.
- `CrossJoin(table)`. `JoinSub`/`LeftJoinSub(sub, alias, ...)`. `db.TableSub(sub, alias)` queries from a derived table.
- `Union` removes duplicates; `UnionAll` keeps them. Selected column counts must match. The first query's order, limit and offset apply to the combined result. `Count`, `Exists` and paginators count the combined rows.

## Raw expressions

| Method | Adds |
|---|---|
| `SelectRaw(sql, args...)` | Column |
| `WhereRaw` / `OrWhereRaw` | Condition, in parentheses |
| `HavingRaw` | Group condition |
| `OrderByRaw` | Ordering |

Bind lists with `db.In(slice)`. `db.Raw("downvotes * ?", 2)` works as a value in `Where`, inserts and updates.

> **Security:** raw SQL is embedded as written. Pass input as `?` arguments only. Never build the SQL string from user input.

## Inserts

The builder doesn't set `created_at`/`updated_at`; prefer `model.Create` for models. [Validate](validation.md) input first.

- `Insert(ctx, db.Values{...}, ...)` takes several rows with the same columns; spread a slice with `rows...`. Every value is a parameter, so split big imports with `slices.Chunk(rows, 1000)`.
- `InsertGetID(ctx, values)` returns the new `id`. On MySQL/MariaDB, `id` must be the auto-increment column.
- `InsertOrIgnore` skips rows that break a unique index and returns the count inserted. `InsertUsing(ctx, cols, sub)` inserts from a query.
- `Upsert(ctx, rows, uniqueCols, updateCols)`: the unique columns need a unique index. `nil` for `updateCols` updates every non-unique column.
- `UpsertSet(ctx, rows, uniqueCols, db.Values{"views": db.Raw("page_views.views + ?", db.Excluded("views"))})` computes the new value. Qualify existing columns with the table name for Postgres.

## Updates and deletes

- `Update(ctx, db.Values{...})` returns the matched count. A value may be a Go value, a `db.Raw`, or a `validation.Sometimes` field, which is skipped when absent.
- `Increment`/`Decrement(ctx, col, n)`. Pass `numeric.Decimal` for money.
- `Update(ctx, db.Values{"options->theme": "dark"})` changes one JSON key.
- `UpdateOrInsert(ctx, match, values)` checks before writing, so concurrent calls may both insert. Prefer `Upsert` for atomic writes.
- Table updates and deletes can't use joins, groups, order or limit; these return an error. Filter with `WhereIn("id", db.Table(...))` instead.
- `Delete(ctx)` returns the deleted count. `Truncate(ctx)` empties a table and resets auto-increment. It fails on Postgres/MySQL when another table's FK refers to the table; use `Delete` there.

## Connections, transactions, locks

- Use another connection with `db.Connection(ctx, "reporting")`. Inside `db.Transaction`, run queries with the function's ctx. To read from the primary despite replicas: `db.Table("orders").On(db.Writer(r)).Find[Order](r, id)`. See [database.md](database.md).
- `LockForUpdate()` blocks other changes and locks; `SharedLock()` allows reads but blocks changes. Use them inside a tx. They always run on the writer. They do nothing on SQLite, which has a single writer anyway, so retry with `db.TransactionWithAttempts`.
- `SkipLocked()` omits locked rows, which suits job-claiming tables. `NoWait()` fails at once; `db.FailureOf` returns `db.LockTimeout`. Both lock for update if no lock is set. They need MySQL 8.0+ or MariaDB 10.6+.

## Debugging

`sql, args, err := q.ToSQL(ctx)` returns the SQL and bindings without running the query. To log every query, set `LOG_LEVEL=debug`; for listeners see [database.md](database.md).
