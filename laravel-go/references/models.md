# Models

A model is a plain Go struct with an `ID` and one field per column, one file per model in the `models` package. There is no base struct and no codegen. Models build on the [query builder](queries.md). Every `model` function takes a ctx: pass `r` in handlers. Create tables with [migrations](migrations.md) first.

```go
type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`                 // nullable column: pointer
	Votes       int64      `json:"votes" db:",default"`  // DB default applies when zero
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`

	User *User `json:"user,omitzero" model:"belongs_to"` // relationship, not a column
}

posts, err := model.Query[models.Post]().WhereGt("votes", 100).Latest("published_at").Get(r)
```

`Get` returns an empty slice when nothing matches, not `nil`, so JSON encodes it as `[]`. Relationships (`model:"belongs_to"`, `With`, `WithCount`, `model.Related`) have their own guide, model-relationships, which has no ref here yet.

## Declaring

| Convention | Rule | Override |
|---|---|---|
| Table | Struct name, snake case, plural: `BlogPost` is `blog_posts`, `Category` is `categories` | `TableName() string` |
| Column | Field name, snake case: `UserID` is `user_id` | `db:"is_admin"` |
| Non-column | Ignored | `db:"-"`, or a `model` tag for a relationship |

Gotcha: `GitHubToken` maps to `git_hub_token`, so tag it if the column is `github_token`.

### Primary keys

| `ID` type | New keys |
|---|---|
| `int64`, `int32`, other ints | Assigned by the DB (e.g. `table.ID()`) |
| `uuid.UUID` | v7 UUID generated on `Create`/`FirstOrCreate`/`InsertMany`/`Upsert` when zero. Tag `db:",default"` to let the DB assign it |
| `string` + `db:",uuid"` | v7 UUID string when empty |
| `string` + `db:",ulid"` | 26-char ULID when empty |
| Plain `string`/custom | You must set it |

A key you set yourself is kept. A custom key type that implements `encoding.TextUnmarshaler` can be parsed from routes by `model.FromRoute`.

### Field types

Any of these can be a pointer `*T` for a nullable column.

| Go type | Column |
|---|---|
| ints, `float32`/`float64`, `bool`, `[]byte` | Numbers, booleans, binary |
| `string`, custom string type | Text, enums |
| `numeric.Decimal` | Exact decimals (money) — see [database.md](database.md) |
| `time.Time` / `date.Date` | Timestamps / calendar dates |
| `uuid.UUID`, `netip.Addr` | UUIDs, IP addresses |
| `db.JSON[T]` | JSON columns |
| `db.Vector` | Embeddings (pgvector / MariaDB) |
| `crypt.Encrypted[T]` | Encrypted columns |

Custom `driver.Valuer` + `sql.Scanner` types also work. An embedded struct (shared `CreatedAt`/`UpdatedAt`) maps as if its fields were declared on the model.

### Database defaults

`model.Create` writes every column, zero values included, so a zero value would overwrite a DB default like `'draft'` with `""`. Tag such fields `db:",default"` (or `db:"state,default"`). A zero tagged field is left out of the `INSERT`, and the stored value is read back into the struct. Go cannot tell an explicit zero from "unset", so to write a zero into a defaulted column use a pointer: `Active *bool`, where `nil` means the default and `&false` writes false.

### Timestamps

If the model has `CreatedAt`/`UpdatedAt` (`time.Time` or `*time.Time`), `model.Create` sets both and every update refreshes `UpdatedAt`. A timestamp you set yourself is kept, which helps imports. Model query `Update`/`Increment`/`Decrement` maintain `updated_at` too. Raw `db.Table` writes do not.

### Enums, JSON, multi-column values

- Enum: `type Plan string` plus constants. It reads and writes as text and works in `WhereEq("plan", models.Pro)` and `db.Values`.
- JSON: `Preferences db.JSON[Preferences]`, read as `user.Preferences.V`. Update one key with `model.Update(r, &user, db.Values{"preferences->theme": "dark"})`, which also reloads the column. Filter with `WhereEq("preferences->theme", "dark")`. More in [queries.md](queries.md).
- Multi-column value: a field tagged `db:",embed"` (e.g. `Total Money`) maps to `total_amount`, `total_currency`. `db:"refund,embed"` maps to `refund_*`. Embed the struct anonymously to drop the prefix. A whole `Money` value works in `Create`/`Update`/`WhereEq`. Sub-columns can be queried by name (`WhereGt("total_amount", 1000)`). JSON output is nested. Works in `db.Table` too.

## Retrieving

| Call | Returns |
|---|---|
| `model.Find[T](r, id)` | One model, or `*db.NotFoundError` (404 via `web.Fail`) |
| `Query().FindMany(r, ids)` | Matching models in the query's order. Missing IDs are skipped |
| `First(r)` | First match, or `NotFoundError` |
| `Sole(r)` | Exactly one, or `NotFoundError` / `*db.MultipleRowsError` |
| `model.Keys(models)` | The primary keys of a slice |
| `Pluck[V](r, col)` / `Value[V](r, col)` | One column, all rows / first row |

`db.IsNotFound(err)` matches `NotFoundError` and `sql.ErrNoRows`. Model queries select every column. For a subset in a custom struct, use `db.Table`. For counts of related rows, use `WithCount` (relationships guide).

### Filtering

| Method | Matches where the column |
|---|---|
| `WhereEq/Ne/Lt/Le/Gt/Ge`, `Where(col, op, v)` | Compares (`Where` also takes `like` / `not like`) |
| `WhereIn` / `WhereNotIn` | Is (not) in a slice or subquery. An empty slice matches nothing |
| `WhereBetween`, `WhereNull` / `WhereNotNull` | Range / NULL |
| `WhereLike(col, pattern, caseSensitive)` | `like` pattern (`OrWhereLike`, `WhereNotLike`, …) |
| `WhereColumn` | Compares with another column |
| `WherePast/Future`, `WhereToday/BeforeToday/AfterToday` | Time vs now / today (UTC) |

- `OrWhere*` joins with OR. `WhereGroup(func(q *model.Builder[T]) *model.Builder[T] {...})` adds parentheses.
- Every column name is checked against the model when the query is built, and a typo panics: `model: Post has no column "vots": its columns are ...`.
- **Security:** because an unknown column panics, allowlist user-supplied column names (sort params, etc.).
- In a join, prefix the joined table's columns (`users.active`). Unprefixed means the model's table. `WhereRaw` skips column validation.
- Builders are immutable. Each clause returns a new builder, so a base query can be reused.

### Aggregates, subqueries, pagination, scopes

- `Count`, `CountDistinct`, `Exists`, `Sum[T]`, `Avg[T]`, `Min[T]`, `Max[T]`. `Sum` returns 0 on no rows. Use `*float64` / `*int64` for `Avg`/`Min`/`Max`, which are NULL on an empty set.
- Subquery: `model.Query[models.User]().WhereEq("banned", true).Select("id")` passed to `WhereIn`, or a `db.Table(...).SelectRaw("avg(votes)")` passed to `WhereGt`. `Select` validates columns too.
- `Paginate(r, r.Page(15))`, `SimplePaginate`, `CursorPaginate`: see [pagination.md](pagination.md).
- Scopes are plain funcs `func(q *model.Builder[Post]) *model.Builder[Post]`, applied with `.Scope(models.Published)`. For parameters, return a scope from a func (`By(userID)`). Conditional clauses use `When(cond, fn)`.

### Chunking, ordering, comparing

- `ChunkByID(ctx, 100)` pages by primary key, so it is safe while updating or deleting. `LazyByID` yields one model at a time. Use `ChunkByIDDesc` / `LazyByIDDesc` for descending order.
- `Chunk` uses the query's `OrderBy` + `OFFSET`. It is for read-only passes. Never mutate rows that affect its filter or order.
- `Chunk`/`ChunkByID`/`LazyByID` support eager loading. `Cursor` streams one query, does not eager-load, and holds the cursor open, so keep the loop body short.
- Ordering: `OrderBy`/`OrderByDesc`, `Latest`/`Oldest`, `OrderBySub`/`OrderBySubDesc(db.Table(...)...)`, and `InOrderOf("priority", models.Urgent, models.High)` (values not listed come last).
- `model.Is(a, b)` compares primary keys only. It returns false for a nil pointer or a zero ID. To compare fields in tests, use `==` / `cmp.Diff`.

## From a route

- `model.FromRoute[models.Post](r, "post")` parses the param into the `ID` type. A parse failure (`/posts/hello`) or a missing row gives `*db.NotFoundError` (404). With a typed key in hand, call `model.Find`.
- Another key for all routes: implement `RouteKeyName() string { return "slug" }`. `web.RedirectRoute("posts.show", "post", &post)` respects it.
- Per route: `{post:slug}` in the path, or `model.FromRouteBy[models.Post](r, "post", "slug")`.
- Scoped: `model.Query[models.Post]().Scope(models.Published).FromRoute(r, "post")` returns 404 for rows outside the scope.
- Nested: `model.Related[models.Post](&user, "posts").FromRoute(r, "post")`. Another user's post returns 404. This also works across `belongs_to_many`.

## Creating

- `model.Create(r, &post)` inserts the row and fills the key, timestamps and DB defaults. On a duplicate, `db.IsUniqueViolation(err)` is true, so you can return a friendly validation error.
- **Security (mass assignment):** validate input into a separate form struct, then copy only the allowed fields into the model. Never validate a request straight into a model, or clients can set `votes`, `is_admin`, etc. See [validation.md](validation.md).
- `model.CreateMany(r, posts)` runs in one transaction with hooks, events and keys. On failure it rolls back and the slice stays unchanged. `model.InsertMany` does multi-row inserts with no keys read back and no hooks or events (for imports and seeders).
- `model.FirstOrCreate[T](r, lookup, extra)` / `model.UpdateOrCreate[T](...)` return `(model, created bool, err)`. Put a unique index on the lookup columns so concurrent calls cannot both insert.
- `model.Upsert(ctx, models, []string{"sku"}, "name", "price")` needs a unique index. It updates the listed columns plus `updated_at` (or every column except identifiers, `id` and `created_at`). No IDs are filled in, and no hooks or events run.
- `model.Replicate(m)` returns a copy with ID, timestamps and relationships zeroed. Edit it, then `model.Create`.

## Updating

- `model.Update(r, &post, db.Values{"title": t})` writes only those columns plus `updated_at`, then reloads them. If nothing changed it skips the query, the `Updating` hook and the `Updated` event. A missing row returns `*db.NotFoundError`.
- Partial PATCH: put `validation.Sometimes[T]` fields straight into `db.Values`, and absent fields are left out. This also works in query `Update`, `model.UpdateJoinRow`, `model.AttachWith` and `model.SyncWith`.
- `model.Save(r, &post)` writes every column except `id`/`created_at` and reloads. It needs a non-zero ID. Use `Create` for new rows.
- `model.Increment` / `model.Decrement(r, &post, "votes", 1)` are atomic SQL, run hooks and events, and update the struct. For other expressions, use `db.Values{"rating": db.Raw("rating * ?", 1.1)}`.
- Many rows: `model.Query[T]()...Update(r, db.Values{...})` (also `Increment` / `Decrement`) refreshes `updated_at`, validates columns and returns the affected count. It runs **no hooks or events**, and it cannot use joins, `OrderBy` or `Limit`.
- `model.Refresh(r, &post)` reloads in place, including loaded relationships. `model.Fresh(r, &post)` returns a new copy without relationships. Both return `NotFoundError` if the row is gone.

## Deleting

- `model.Delete(r, &post)` returns `NotFoundError` if the row is already gone.
- `model.Destroy[T](r, ids...)` loads and deletes in one transaction and runs `Deleting` / `Deleted` for each model. It returns the count and skips missing IDs.
- `model.Query[T]()...Delete(r)` is plain SQL with no hooks or events.

## Transactions

Inside `db.Transaction(r, func(ctx context.Context) error {...})`, pass that `ctx` to every model call. A call that passes `r` runs outside the transaction and does not roll back. See [database.md](database.md).

## Serializing

- Models encode via `json` tags (`web.JSON`, [Inertia](inertia.md) props). Tag secrets `json:"-"`: password, remember token, internal notes.
- A `crypt.Encrypted` field **without** `json:"-"` fails to marshal, so it cannot leak by accident.
- `omitzero` leaves out unloaded relationships and zero values.
- When the API shape differs from the model, return a dedicated response struct (`PublicProfile{ID, Name}`).

## Hooks

Hooks are pointer-receiver methods that run inside each single-model write, before the row changes. A hook may change pending values, or return an error to abort the write.

| Hook | Gets | Runs |
|---|---|---|
| `Creating(ctx) error` | The model to insert | Before insert. Changes are written |
| `Updating(ctx, values db.Values) error` | Current model + the incoming `values` | Before update. Changes to `values` are written |
| `Deleting(ctx) error` | The model | Before delete |

- In `Updating` the model still holds its old values. Read new ones from `values` (`model.Save` passes every column).
- Hooks run in the write's transaction, and `ctx` carries it, so hook queries roll back with the write.
- To map a hook error (`ErrLocked`) to a status, use `errors.Is` in the handler, or give the error a `StatusCode() int` method ([errors.md](errors.md)).

## Events

After each single-model write, Laravel dispatches `model.Created[M]`, `model.Updated[M]` or `model.Deleted[M]` ([events.md](events.md)). Listeners read `e.Model`. `model.Updated` also has `e.Changes` and `e.Changed("email")`, which returns `Old`/`New`.

- Inside a transaction, listeners wait for the commit and are skipped on rollback. To run one inside the transaction, register it with `laravel.ListenAtDispatch`.
- `event.Muted(ctx)` writes without events (e.g. seeders). Hooks still run, so slugs etc. are still set. See [seeding.md](seeding.md).

| Write | Hook | Event |
|---|---|---|
| `model.Create`, `CreateMany`, `CreateRelated`, `CreateManyRelated` | `Creating` | `Created` |
| `model.FirstOrCreate` | `Creating` on insert | `Created` on insert |
| `model.UpdateOrCreate` | `Creating` / `Updating` | `Created` / `Updated` |
| `model.Update`, `Save`, `Increment`, `Decrement` | `Updating` | `Updated` |
| `model.Delete`, `Destroy` | `Deleting` | `Deleted` (each) |
| `model.Upsert`, `InsertMany`, query `Update`/`Delete` | None | None |

## Testing

Seed rows with factories (`client.Create(factories.Post.For("user", user))`), hit routes, and assert with `client.AssertModelMissing(&post)` and the other DB assertions. `tests.New` refreshes the DB. Auto-increment keeps counting across tests, so assert against IDs returned by factories, never hard-coded `1`.
