# Schema Builder

The `schema` package describes tables once in Go and writes the SQL for PostgreSQL, MySQL, MariaDB and SQLite. You usually call it in migrations (see [migrations.md](migrations.md)). It changes the database that `ctx` runs on, which in a migration is the migration's transaction.

```go
return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
	table.ID()
	table.ForeignID("user_id").Constrained().CascadeOnDelete()
	table.String("title")
	table.String("slug").Unique()
	table.Text("body").Nullable()
	table.Timestamp("published_at").Nullable()
	table.Timestamps()

	table.Index("user_id", "published_at")
})
```

## Tables

- `schema.Create(ctx, name, fn)` creates a table, and `schema.Alter(ctx, name, fn)` changes one. Columns you define in `Alter` are added.
- `schema.Rename(ctx, from, to)`, `schema.Drop` (errors if missing), `schema.DropIfExists`.
- Each function runs at once and returns an error. Check each error before the next change.
- SQLite can't change or drop a column, or add a foreign key, in place. Laravel rebuilds the table and keeps its rows and indexes.
- A rename keeps the old index and FK names (like `articles_user_id_foreign`). Drop them by the old names later.

### Table options (in `Create`)

| Method | Effect |
|---|---|
| `Temporary()` | Temp table, visible only to this session |
| `Engine("InnoDB")`, `Charset("utf8mb4")`, `Collation(...)` | MySQL/MariaDB only |
| `Comment("...")` | PG, MySQL, MariaDB. Works in `Alter` too |

Other databases ignore options they don't support.

## Column types

Methods take the column name, except those shown with `()`.

| Method | Column |
|---|---|
| `ID()` | Auto-increment big int PK `id` |
| `Increments`, `BigIncrements`, `MediumIncrements`, `SmallIncrements`, `TinyIncrements` | Auto-increment PK of that size |
| `Integer`, `BigInteger`, `MediumInteger`, `SmallInteger`, `TinyInteger`, `Float`, `Double` | Numbers |
| `Decimal(name, total, places)` | Exact decimal |
| `Boolean`, `Year`, `Binary` | As named |
| `Char`, `String` | Up to 255 chars. `.Length(n)` changes it |
| `TinyText`, `Text`, `MediumText`, `LongText` | Long text. Only MySQL/MariaDB distinguish sizes |
| `Enum(name, vals...)`, `Set(name, vals...)` | Listed values. `Set` is MySQL/MariaDB only |
| `JSON`, `JSONB` | JSON. Only PG distinguishes `JSONB` |
| `Date`, `Time`, `TimeTZ` | Date or time of day |
| `DateTime` | Wall-clock date and time, no time zone |
| `Timestamp` | A moment, written in UTC |
| `Timestamps()`, `SoftDeletes()`, `RememberToken()` | Nullable `created_at`/`updated_at`, `deleted_at`, `remember_token` |
| `UUID`, `ULID`, `IPAddress`, `MACAddress` | As named |
| `ForeignID`, `ForeignUUID`, `ForeignULID` | Key of another table, ready for a [foreign key](#foreign-keys) |
| `Geometry`, `Geography` | Spatial. PG needs PostGIS |
| `Vector(name, dimensions)` | Embedding, see [Vector columns](#vector-columns) |
| `Morphs`, `UUIDMorphs`, `ULIDMorphs` (+ `Nullable` forms) | `{name}_type` + `{name}_id`, indexed together |

### Go types

| Columns | Go type |
|---|---|
| `ID`, `ForeignID`, integers, `Year` | `int64` (or smaller int) |
| `Float`, `Double` | `float64` |
| `Decimal` | `numeric.Decimal` |
| `Boolean` | `bool` |
| `Char`, `String`, text, `Enum`, `Set`, `ULID`, `MACAddress`, `Time`, `TimeTZ` | `string` |
| `UUID`, `ForeignUUID` | `uuid.UUID` |
| `IPAddress` | `netip.Addr` |
| `JSON`, `JSONB` | `db.JSON[T]`, `string` or `[]byte` |
| `Date` | `date.Date` or `time.Time` |
| `DateTime`, `Timestamp`, timestamp helpers | `time.Time` |
| `Binary` | `[]byte` |
| `Vector` | `db.Vector` |

A `.Nullable()` column reads into a pointer (`*string`, `*time.Time`), nil for NULL. Details in [database.md](database.md).

## Modifiers

Columns are `not null` unless you say otherwise.

| Modifier | Effect |
|---|---|
| `.Nullable()`, `.Default(v)` | Allow NULL, set a default |
| `.UseCurrent()`, `.UseCurrentOnUpdate()` | Current-time default. On update: MySQL/MariaDB only |
| `.StoredAs(expr)`, `.VirtualAs(expr)` | [Generated column](#generated-columns) |
| `.Unsigned()`, `.After(col)`, `.First()`, `.Invisible()`, `.Charset(n)` | MySQL/MariaDB only |
| `.AutoIncrement()` | Auto-increment, which also makes it the PK |
| `.StartingValue(n)` | First auto-increment value (PG, MySQL, MariaDB) |
| `.Length(n)` | `String`, `Char`, `Binary` |
| `.Precision(n)` | Fractional seconds (overrides the connection's time precision), or `Float` bits |
| `.Comment(t)`, `.Collation(n)` | Comment (PG, MySQL, MariaDB), collation |
| `.Instant()`, `.Lock(...)` | [Large tables](#changing-large-tables) |
| `.Primary()`, `.Unique()`, `.Index()`, `.FullText()`, `.SpatialIndex()` | Index on the column |

To add several columns after one column on MySQL/MariaDB, define them in `table.After("password", func(table *schema.Blueprint) {...})`. They keep the order you write. Other databases add them at the end.

### Defaults

- `.Default` takes a string, number, bool or `db.Raw`. Laravel escapes literals and copies `db.Raw` verbatim.
- MySQL accepts an expression default only in parentheses: `db.Raw("(current_date)")`. PG and SQLite accept the parentheses too.
- For a model to omit the column on insert so the default applies, tag its field `db:",default"`.

### Generated columns

`.StoredAs("price * quantity")` computes the value on write and stores it. `.VirtualAs(expr)` computes it on read, and needs PG 18+ on PostgreSQL.

### Changing, renaming, dropping

- Define the column again in `Alter` and end with `.Change()`. The new definition replaces the old one, so list every modifier again. A nullable column not marked `.Nullable()` becomes `not null`.
- PG cast for a type it can't convert: `table.Date("birthday").Change().Using("birthday::date")`.
- `RenameColumn(from, to)`. `DropColumn(names...)` also drops indexes on those columns.
- `DropTimestamps`, `DropSoftDeletes`, `DropRememberToken`, `DropMorphs` undo their helpers.

## Indexes

| Method | Index |
|---|---|
| `Primary(cols...)` | Primary key |
| `Unique(cols...)` | Unique |
| `Index(cols...)` | Plain |
| `FullText(cols...)` | Full-text (PG, MySQL, MariaDB). See [queries.md](queries.md) |
| `SpatialIndex(cols...)` | Spatial, not on SQLite |
| `VectorIndex(col)` | Cosine distance (PG, MariaDB) |

- Default name: `{table}_{columns}_{kind}`, like `users_email_unique`. Override with `.Name("...")`.
- `.Algorithm("gin")` picks the algorithm. PG full-text uses `english`; `.Language("simple")` changes it. Give the search the same language.
- Drop by name with the matching method: `DropUnique`, `DropIndex`, `DropFullText`, `DropSpatialIndex`, `DropVectorIndex`. `DropPrimary()` takes no args. Rename with `RenameIndex(from, to)`.

## Foreign keys

- `table.ForeignID("user_id").Constrained()` references `id` on `users`, guessed from the column name.
- Other table or column: `.References("teams", "uuid")`. Existing or multi-column keys: `table.Foreign(cols...).References(...)`.
- Chain column modifiers like `.Nullable()` before `Constrained`/`References`. Those return the foreign key, not the column.

| Method | When parent is deleted/updated |
|---|---|
| `CascadeOnDelete()`, `CascadeOnUpdate()` | Delete the row, or change its key |
| `RestrictOnDelete()`, `RestrictOnUpdate()` | Refuse |
| `NullOnDelete()`, `NullOnUpdate()` | Set the key to NULL |
| `NoActionOnDelete()`, `NoActionOnUpdate()` | Refuse, checked at statement end |

- Name: `{table}_{columns}_foreign`, override with `.Name`. Drop with `DropForeign(name)`, or the FK and column together with `DropConstrainedForeignID(col)`.
- `schema.WithoutForeignKeyConstraints(ctx, func(ctx context.Context) error {...})` runs the function in a transaction with checks off, and turns them back on even on error. Run queries with the function's `ctx`.
- On PG and SQLite, references must be valid when the function returns. PG only delays checks for FKs created with `.Deferrable()`.

## Check constraints

`table.Check("products_price_check", "price >= 0")`. The condition takes no bound args, so write values into the SQL. Remove with `table.DropCheck(name)` in `Alter`.

## Vector columns

- PG with pgvector, or MariaDB 11.7+. `schema.EnsureVectorExtension(ctx)` installs pgvector on PG and does nothing on MariaDB.
- `table.Vector("embedding", 1536).Index()` adds a cosine-distance index. On an existing column, use `table.VectorIndex("embedding")` in `Alter`, not `Index`.
- MariaDB indexes at most one vector column per table, and that column must be `not null`.

## Changing large tables

- PG: `table.Index("last_seen_at").Online()` builds the index concurrently. That can't run in a transaction, so set `NoTransaction: true` on the migration's entry (see [migrations.md](migrations.md)). Others ignore `.Online()`.
- MySQL/MariaDB: `.Instant()` changes only metadata, without copying rows. `.Lock(schema.LockNone)` keeps reads and writes going; `.Lock(schema.LockShared)` keeps reads going.
- If the database can't meet those limits, the statement fails rather than block or copy. Others ignore both.

## Inspecting the schema

| Function | Returns |
|---|---|
| `HasTable(ctx, t)`, `HasView(ctx, v)` | Whether it exists |
| `HasColumn(ctx, t, c)`, `HasColumns(ctx, t, cols...)` | Whether the table has the column(s) |
| `HasIndex(ctx, t, nameOrCols...)`, `HasUnique(...)` | Index by name, or on those columns in order |
| `Tables(ctx)`, `Views(ctx)` | Tables and views |
| `Columns(ctx, t)`, `Indexes(ctx, t)`, `ForeignKeys(ctx, t)` | Table details |
| `Types(ctx)` | PG's own types, like enums |

`Columns` reports types and defaults as each database spells them, so output differs per database.
