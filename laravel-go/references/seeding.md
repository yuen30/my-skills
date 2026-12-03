# Seeding

A seeder is a named function that fills the database with initial or test data. `db:seed` runs every seeder in the list, in order.

```go
// database/seeders/seeders.go
var All = []laravel.Seeder{
	{Name: "users", Run: users},
	{Name: "roles", Run: roles},
	{Name: "posts", Run: posts},
}

func roles(ctx context.Context) error {
	_, err := db.Table("roles").InsertOrIgnore(ctx,
		db.Values{"name": "admin"},
		db.Values{"name": "editor"},
	)

	return err
}
```

## Writing seeders

- Each seeder is a `laravel.Seeder` with `Name`, `Run func(ctx) error`, and optionally `WithoutEvents`. `Name` is what you pass to `db:seed` to run it alone.
- Give each seeder its own file in `database/seeders`, then list it in `All`. Pass `All` as `Options.Seeders` in `bootstrap/app.go`.
- List order is run order, so put a seeder after the ones whose rows it needs.
- Package seeders run before the app's (see [packages.md](packages.md)).
- `ctx` carries the run's transaction, so every write commits or rolls back with the run. It reaches the rest of the app like a command's ctx: `config.From(ctx)`, `storage.From(ctx)` (see [storage.md](storage.md)), models, the query builder ([queries.md](queries.md)) and raw SQL.

## Factories

- Use model factories for realistic data: `factories.User.Has("posts", 5, published).CreateMany(ctx, 10)`.
- For thousands of rows you don't need back as models, call `InsertMany` instead of `CreateMany`. It writes many rows per statement.

## Calling other seeders

- `laravel.CallSeeder(ctx, "posts")` runs another seeder first. Its rows join the run's transaction.
- Each seeder runs at most once per `db:seed` run, even when listed and called. A seeder may call its dependencies without creating duplicates.
- For a helper that runs more than once with different args, write a plain function that takes `ctx`, not a seeder.

## Muting model events

- Set `WithoutEvents: true` on a seeder to mute model events for it. To mute single writes, pass `event.Muted(ctx)` (see [events.md](events.md)).
- Model hooks still run, so fields set in `Creating` (like slugs) are still set.
- To also mute the seeders it calls, pass `event.Muted(ctx)` to `laravel.CallSeeder`.

## Seeders you can run again

- A plain create fails the second time on a unique index. Locally, `migrate:fresh --seed` starts empty.
- For seeders you run in production, use `model.FirstOrCreate`, `model.UpdateOrCreate`, `model.Upsert` or `InsertOrIgnore`.
- Rows the app needs before it can serve requests belong in a migration (see [migrations.md](migrations.md)), not a seeder.

## Running

```shell
laravel db:seed
laravel db:seed posts
laravel migrate:fresh --seed
laravel migrate:fresh --seeder posts
laravel db:seed --database reporting
```

- Prints each seeder with its duration. A seeder that calls another finishes after it.
- Each run is one transaction, so a failure rolls back everything the run wrote.
- MySQL/MariaDB commit early on statements that change a table (`TRUNCATE`, `CREATE TABLE`). Rows written before them are kept.
- For FK ordering problems, wrap writes in `schema.WithoutForeignKeyConstraints` (see [schema.md](schema.md)). On PG this covers only `.Deferrable()` FKs.
- `migrate` accepts `--seed`/`--seeder` too.
- `--database` runs the seeders in a transaction on that connection.

## Production

`db:seed` asks for confirmation in production. Pass `--force` in deploy scripts, and run the binary:

```shell
./app db:seed roles --force
```

## Tests

For seeding inside tests (per test, or once per test database copy), see the testing guide's "seeding the database" section at laravel.com/go/docs/testing.
