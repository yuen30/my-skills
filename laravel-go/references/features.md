# Feature flags

A feature is a Go function that decides its first value for a user, a team, or the whole app. Laravel stores that value. Later checks read the stored value until you change or forget it. Package: `feature`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `FEATURE_STORE` | `database` | `database`, `memory`, or a package store name |
| `DB_FEATURE_CONNECTION` | default DB | Connection for the `database` store |
| `DB_FEATURE_TABLE` | `features` | Table for the `database` store |

- `memory` is per process and lost on stop. Laravel uses it automatically when `DATABASE_URL` is not set.
- Create the table with a migration listed in `migrations.All`, then `laravel migrate`:

```go
func createFeaturesTable(ctx context.Context) error { return feature.CreateTable(ctx) }
```

- The unique index on `name` and `scope` makes concurrent first checks agree on one value.

## Defining

```go
// features/features.go
var NewAPI = feature.Define("new_api", func(ctx context.Context, user *models.User) (bool, error) {
	return user.IsStaff || lottery.Odds(1, 100).Draw(ctx), nil
})

var All = []feature.Definition{NewAPI, PurchaseButton, BillingV2}
```

- The func runs once per scope, on the first check. The result is stored. Each user gets one lottery draw.
- List every feature in `Options.Features: features.All` (`bootstrap/app.go`). Checking an unlisted feature panics. The list also catches duplicate names, drives sharing, and drives `--except-defined` purges.
- Package features come from `app.Features`. Do not list them yourself.
- Stored under the name string, not the Go variable. Keep the name when you rename the variable. Changing it orphans stored values.
- The func gets the check's ctx: it may query, use `services.From(ctx)` or `config.From(ctx)`.
- Func error: the check fails, nothing is stored, the next check reruns it.
- Config changes later do not change values already stored.

## Rich values

- Return any type `encoding/json` encodes (for example `type ButtonColor string`). Stored as JSON.
- The zero value (`""`, nil pointer) means inactive.
- A stored value that no longer decodes into the type: the func reruns and the new result is stored.

## Checking

Every check names a feature and a scope.

```go
// models/user.go
func (u *User) FeatureScope() string { return feature.KeyOf("User", u.ID) }

user := r.User[models.User]()
active, err := feature.For(user).Active(r, features.NewAPI)
color, err := feature.For(user).Value(r, features.PurchaseButton)
```

- `Value` returns the typed value (bool or rich).
- Values are memoized for the rest of the request. Each command run and each job attempt reads the store again.
- Teams: give `Team` a `FeatureScope` with `feature.KeyOf("Team", t.ID)`. The func takes `*models.Team`. Never change the kind string: that orphans values.
- Features are typed to their scope. Checking a team feature for a user does not compile.
- Guests: `r.User` returns nil. A nil scope is inactive and the func does not run. Add `.ForGuests()` to run the func with nil. All guests share one stored value.
- App-wide: func takes `feature.Global`. Use top-level funcs with no scope: `feature.Active(r, features.MaintenanceBanner)`.

### Middleware

```go
route.Middleware(middleware.RequireFeature(features.NewAPI)).Get("/servers", servers.Index)
```

- User features read the logged-in user. `feature.Global` features check the global scope.
- Inactive responds `400 Bad Request`. One `RequireFeature` per required feature.
- `.Otherwise(func(r *web.Request) *web.Response {...})` runs in place of the handler.
- Custom scope: `.For(func(r *web.Request) (*models.Team, error) {...})`.
- See [middleware.md](middleware.md).

### Sharing with pages

- `feature.For(user).All(r)` returns every feature of that scope type, keyed by stored name. Inactive is `false`, rich is the variant. Add it to the Inertia `share` props (see [inertia.md](inertia.md)).
- That map leaves out app-wide features. Add `feature.All(r)` if pages need them.
- Views have a built-in `feature` func: `{{if feature "new_api"}}`, `{{if eq (feature "purchase-button") "tart-orange"}}`. Other scope or mail views: `{{if feature "billing_v2" .Team}}`. Unknown name fails the render. See [views.md](views.md).

> WARNING: hiding a link or button does not protect the route behind it. Check the feature in the handler too, or guard the route with `RequireFeature`.

### Eager loading

`feature.Load(r, features.BillingV2, teams...)` before a loop reads every scope's value in one query.

## Before hooks

```go
.Before(func(ctx context.Context, user *models.User) (bool, bool) {
	if os.Getenv("CHECKOUT_PAUSED") != "true" { return false, false }
	return user.IsStaff, true
})
```

- Runs on every check, before the store is read.
- Second result `true`: the hook's value decides and the stored value is kept. `false`: the stored value decides.
- `.env` is loaded into the process env at startup, so `os.Getenv` sees it.

## Updating values

```go
flags := feature.For(user)
flags.Activate(r, features.NewAPI)                                     // bool features
flags.ActivateWith(r, features.PurchaseButton, features.TartOrange)    // rich features
flags.Deactivate(r, features.NewAPI)
flags.Forget(r, features.PurchaseButton)                               // next check reruns the func
```

- App-wide: same names at top level, like `feature.Deactivate(r, features.MaintenanceBanner)`.
- `feature.ForEveryone().Activate(...)` / `ActivateWith` / `Deactivate` change only already-stored values. Unchecked scopes still get the func's result. Update the func too when you finish a rollout.
- `feature.ForEveryone().Forget(...)` deletes every stored value of the feature.

### Purging

- `laravel feature:purge new_api purchase-button` deletes stored values of named features.
- No names purges everything. `--except <name>` (repeat per feature) keeps some.
- `--except-defined` purges only features no longer in `Options.Features`. Good during a deploy.

## Features by name

- `feature.Find(r, name)` returns a `feature.Definition` and `false` when unknown.
- `ValueOf` and `Set` take a `Definition` and untyped values (JSON input): `feature.For(&user).Set(r, flag, input.Value)`.
- The value must match what the type encodes to. `false` or `null` deactivates. A mismatch responds `422` and stores nothing.
- `feature.Defined(r)` lists every defined feature.
- SECURITY: protect admin routes that call `Set` with authorization.

## Custom stores

Implement `feature.Store`: `Get`, `Add`, `Set`, `UpdateAll`, `Forget`, `Purge`, `Names`. Values are opaque JSON bytes keyed by feature name and scope key. Return them unchanged.

- `Add` must check and store atomically (insert ignoring a unique-key conflict), so concurrent first checks agree.
- Register in `Register`: `app.FeatureStore("redis", stores.NewRedisFeatureStore(...))`. Select with `FEATURE_STORE=redis`.
- Tests stay on `memory`.

## Testing

- Tests use `memory`. Each test has an empty store and needs no table.
- `feature.Fake(client.Context(), features.NewAPI, true)` pins a value for every scope. Call again to change it.
- `feature.FakeUsing(client.Context(), features.NewAPI, func(user *models.User) bool { return user.ID == 1 })` for per-scope values.
- Lottery features: `laraveltest.Lottery(lottery.AlwaysWin)` or `AlwaysLose`. In HTTP tests prefer `feature.Fake` over `lottery.Fix`: session middleware may use up fixed draws first.
