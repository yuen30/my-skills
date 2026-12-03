# Model Factories

A factory gives each column of a model a sensible default, so tests and seeders set only the columns they care about.

```go
// database/factories/user.go
var User = factory.New(func(fake *factory.Faker) models.User {
	return models.User{
		Name:            fake.Name(),
		Email:           fake.Unique().Email(),
		EmailVerifiedAt: new(fake.Now()),
		Password:        fake.Password(),
	}
})

func Unverified(_ *factory.Faker, user *models.User) { user.EmailVerifiedAt = nil }
```

## Defining

- `factory.New(definition)` returns a `*factory.Factory[T]`. Keep it in a package var in `database/factories`, one file per model (`post.go`). Every file is in package `factories`, so callers use `factories.Post`.
- Nothing is registered: factories and states are plain Go values.
- Inserts go through `model.Create`, so hooks, events, timestamps and DB defaults behave as in a handler ([models.md](models.md)). Each `Create`/`CreateMany` call is one tx, so the model, its parents and its children commit or roll back together.
- The definition sets every column that has no DB default. Skip the ID, the timestamps and any `db:",default"` column.
- When you add a required column to a model, add it to the factory too, or the tests that use the factory break.

## Parents

```go
var Post = factory.New(func(fake *factory.Faker) models.Post {
	return models.Post{Title: fake.Sentence()}
}).For("user", User)
```

- `For("user", User)` creates a user per post in the same tx, sets `user_id` and fills `post.User`.
- When the caller supplies a user (a later `For`, a `Has` from the parent, or a state that sets `UserID`), the `User` factory is skipped completely.
- `morph_to` relationships accept a factory too: `For("commentable", Post)`.

## States

- A state is `func(fake *factory.Faker, m *T)` that changes the columns it needs.
- Apply states with `.State(a, b)`. They run after the definition, in the order given, so the last state wins on a shared column.
- Parameterized state: write a func that takes the value and returns the state (`factories.Titled("Hello")`).
- Factory methods return a new factory and leave the original unchanged. Save shared variations: `var PublishedPost = Post.State(Published)`.

> NOTE: In states, read time from `fake.Now()`, `fake.Past` or `fake.Future`, never from `time.Now()`. The faker uses the app clock, so time travel in tests still works.

## Creating

| Call | Where | Result |
|---|---|---|
| `client.Create(f)` | test | One model as stored (ID, timestamps, defaults). Fails the test on error |
| `client.CreateMany(n, f)` | test | Slice of models, all in one tx |
| `client.Make(f)` | test | Built but not inserted. ID is zero. Creates no parents |
| `client.InsertMany(n, f)` | test | Batched insert. Fails the test on error |
| `f.Create(ctx)` / `f.CreateMany(ctx, n)` / `f.InsertMany(ctx, n)` | seeder | Return an error. Join the seeder's tx ([seeding.md](seeding.md)) |

- Test-client rows go through the client's DB, so `laraveltest.RefreshDatabase` removes them after the test.
- Every factory in one `db:seed` run shares one faker. Unique values do not repeat across seeders, and the password is hashed once.
- Factories dispatch model events for each model, so listeners run (for example, welcome emails). To seed without events, pass `event.Muted(ctx)` ([events.md](events.md)).
- `Make` suits code that never reads the DB, such as policies or formatters. Pass `For` a model that exists if the code needs a parent.

### Overrides and sequences

```go
taylor := client.Create(factories.User, func(u *models.User) { u.Name = "Taylor" })

users := client.CreateMany(10, factories.User.Sequence(func(_ *factory.Faker, u *models.User, i int) {
	if i%2 == 1 { u.EmailVerifiedAt = nil }
}))
```

- An override runs after the states, and the compiler checks the field names and types. Overrides combine with `Has`.
- An override passed to `CreateMany` applies to every model. For per-model values, use `Sequence` (the index `i` is zero-based).

## Relationships

Methods take the relationship name in snake case (see [relationships.md](relationships.md)). A wrong name or a wrong relationship kind panics with the fix.

| Method | Kind | Does |
|---|---|---|
| `Has("posts", 3, f)` | `has_many`, `morph_many`, `belongs_to_many`, morph-to-many | Creates children per model (and join rows for many-to-many) |
| `HasOne("profile", f)` | `has_one` | Creates one child |
| `For("user", modelOrFactory)` | `belongs_to`, `morph_to` | Gives a parent: an existing model, or a factory (one new parent per model) |
| `Attach("tags", t1, t2)` | `belongs_to_many`, morph-to-many | Links existing models or keys |
| `HasWith("tags", 2, f, func(i int) db.Values)` | many-to-many | `Has` plus join-row values by index |
| `AttachWith("tags", map[int64]db.Values{...})` | many-to-many | `Attach` plus join-row values per key |
| `Recycle(modelOrSlice)` | any `For` | Reuses a model wherever a `For` would create one of that type |

- `Has` sets the child's foreign key, so the child factory's own `For` does not run. The returned models hold the written relationships with no extra queries. Morph children also get their type column and `morph_to` field set.
- You can nest `Has` calls: `User.Has("posts", 3, Post.Has("comments", 2, Comment))` creates 5 users, 15 posts and 30 comments in one tx when called with `CreateMany(5, …)`.
- A later `For` on the same relationship replaces the factory's own `For`. To give several models one shared parent, create the parent first and pass the model.
- `For` sets the type column for `morph_to`. `For` panics on a model whose ID is zero: create it first, or pass its factory.
- `Has` and `Attach` set the type column on morph-to-many join rows.
- `Recycle` reaches nested factories, including the factories passed to `For`. A slice picks a random model per parent.

## AfterCreating

```go
var Admin = User.AfterCreating(func(ctx context.Context, user *models.User) error {
	role, _, err := model.FirstOrCreate[models.Role](ctx, db.Values{"name": "admin"}, nil)
	if err != nil { return err }
	return model.Attach(ctx, user, "roles", role)
})
```

- Runs for each created model inside the create's tx. Relationships written by `Has` are already loaded.
- Write with the callback's `ctx`. An error rolls back the whole create, and the caller gets the error.

## InsertMany

- Batched multi-row inserts for thousands of rows you do not need back. Returns only an error.
- Sets timestamps. Skips hooks, events and `AfterCreating`.
- Cannot create related models. Give it existing parents (`Recycle`, a model passed to `For`, or a state that sets the foreign key). Otherwise it errors before writing any row.

## Fake data

| Method | Returns |
|---|---|
| `Name`, `FirstName`, `LastName`, `UserName` | Person names |
| `Email` | Address at `example.com`/`.org`/`.net` (cannot receive mail) |
| `Word`, `Words(n)`, `Slug`, `Sentence`, `Paragraph`, `Paragraphs(n)` | Lorem ipsum text |
| `Number(min, max)`, `Decimal(min, max, places)`, `Float(min, max)` | `int`, `numeric.Decimal`, `float64` |
| `Boolean(pct)`, `Pick(values...)` | `true` pct% of the time; one of the values |
| `Past(d)`, `Future(d)`, `Between(a, b)` | `time.Time` relative to app time |
| `PastDate(d)`, `FutureDate(d)`, `DateBetween(a, b)` | `date.Date` |
| `Company`, `StreetAddress`, `City`, `State`, `PostalCode`, `Country`, `CountryCode`, `PhoneNumber` | Address book data |
| `URL`, `IPv4`, `IPv6` | Addresses reserved for docs |
| `UUID`, `ULID`, `Alphanumeric(n)` | Identifiers |
| `Password` | Hash of `"password"` |

- `fake.Unique().Email()` never repeats a value. After repeats, it appends a number (`ayla.hirthe.2@example.net`).
- `Unique().Number(..)` and `Unique().Alphanumeric(..)` cannot append a number, so they panic when the range is nearly used up.
- `Unique()` tracks only generated values. It does not see rows already in the table.
- `Password()` is a bcrypt hash made once with the app hasher and reused. 1,000 users cost one hash.
- Repeatable values: the test client seeds its faker from the test name. Outside tests, use `ctx = factory.WithFaker(ctx, &factory.Faker{Hasher: hash.From(ctx), Seed: 42})`.

## Testing

```go
user := client.Create(factories.User)
post := client.Create(factories.Post.For("user", user))
client.ActingAs(&user).Delete(fmt.Sprintf("/posts/%d", post.ID)).AssertRedirect("/posts")
client.AssertModelMissing(&post)
```

- Fake values change between tests. Assert against values the test set, or read them from the returned models (`user.Email`).
- Database assertions (`AssertModelExists`, `AssertModelMissing`) are covered in [testing.md](testing.md).
