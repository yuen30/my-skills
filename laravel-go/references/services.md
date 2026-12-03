# Services

Shared dependencies built once at startup: API clients, SDKs, custom settings.

## The services package

`services/services.go` holds the `Services` struct, `New` and `From`:

```go
type Services struct {
	Billing *billing.Client
}

func New(env *config.Env, app *laravel.App) Services {
	return Services{
		Billing: billing.NewClient(env.String("STRIPE_KEY", ""), env.String("BILLING_CURRENCY", "usd")),
	}
}

func From(ctx context.Context) *Services { return laravel.ServicesOf[*Services](ctx) }
```

- `bootstrap/app.go` registers it: `Services: laravel.BuildServices(services.New)`.
- Laravel calls `New` once, after its own subsystems (database, cache, queue, tracing). Every request, job, listener and command shares the result.
- Services live on the app, not in globals. Each test builds its own `Services`.
- Built-ins (database, cache, mailer, storage disks, queue) are already on the context through their packages, e.g. `db.Table`, `mail.To`. Add only your own clients, SDKs and settings.
- An invalid env value, e.g. text where `env.Int` expects a number, stops startup and lists the problem.

## Building services

- Write each client in its own package, e.g. `billing.Client`, and wire it in `New`.
- Secrets: empty fallback in `New`. Return an error when the client is called without the key, e.g. `"billing: STRIPE_KEY is not set"`. `New` runs for every console command, so failing there breaks `laravel key:generate` on a fresh clone.
- Dependencies: build the first one in `New` and pass it to the next constructor, e.g. `tax.NewCalculator(...)` into `billing.NewClient(..., taxCalculator)`. The compiler catches missing arguments.
- Start with concrete pointer types, e.g. `*billing.Client`. Use an interface field, e.g. `geo.Geocoder`, only for several implementations or an in-memory fake in tests.
- An integration that needs only a base URL, token and timeout needs no package. Store an `*httpclient.Client` template:

```go
GitHub: httpclient.BaseURL("https://api.github.com").Token(env.String("GITHUB_TOKEN", "")).AcceptJSON().EnsureSuccessful(),
```

A template from `httpclient.BaseURL` routes through the app in the context you pass to `Get` or `Post`, so `httpclienttest` still intercepts it.

## Using services

- Handlers and middleware: `services.From(r).Billing.Charge(r, 2000)`.
- Jobs, listeners, commands, scheduled tasks, domain packages: `services.From(ctx)`.
- Installed Laravel packages expose their own `From`, e.g. `inspire.From(r)`.

## Organizing

Keep `services/` thin: only `Services`, `New`, `From`. One root package per integration or domain area:

```text
services/services.go   # Services, New, From
billing/               # client.go, middleware.go (billing.Subscribed)
geo/                   # geocoder.go (interface), mapbox.go
orders/place.go        # domain functions, e.g. orders.Place(ctx, ...)
handlers/orders/       # handlers calling orders.Place(r, ...)
```

All files in `services/` share one package, so 10 integrations there need prefixed names (`StripeClient`, `SearchClient`). Separate packages keep names short: `billing.Client`, `search.Client`.

**Belongs on `Services`:** values that need startup config, an external SDK or connection pool, a reusable `httpclient.Client`, or shared in-process state such as a buffered metrics writer.

**Does not belong:**
- Stateless domain logic. No zero-field `OrderService`. Write plain `ctx`-first functions, e.g. `orders.Place(ctx, userID, totalCents)`, that call `services.From(ctx)` and `model.Create`.
- Per-request values (logged-in user, tenant). Read the user with `r.User` (or `auth.User` from a `ctx`), or add the value to the request context. See [context.md](context.md).

## Import cycles

Imports flow one way:

```text
bootstrap -> handlers, jobs, commands -> orders -> services -> billing, search, geo
```

- `bootstrap` imports routes, handlers, jobs, commands and `services`. Never import `bootstrap` from them.
- `services` imports integration packages, so `billing` must not import `services`. Pass what it needs into `billing.NewClient` from `New`.

## Concurrency

The one `*services.Services` instance is shared by all goroutines. Each service must be safe for concurrent use.

- Never store per-request values (user, locale) in service fields. Pass them as method arguments or read them from `ctx`.
- Protect mutable state (cache map, metrics buffer) with `sync.Mutex` or atomics. Run `go test -race ./...`.

## Testing

Each `tests.New(t)` builds a fresh `*services.Services` from the test env (`.env.testing` or `.env`, `tests/tests.go` overrides, per-test `laraveltest.Env`). Three ways to control dependencies:

1. Set env: `tests.New(t, laraveltest.Env(map[string]string{"BILLING_CURRENCY": "eur"}))`.
2. Replace a field: `services.From(client.Context()).Geocoder = &fakeGeocoder{}`, or point it at an `httptest.Server`. Nothing to restore.
3. Fake HTTP with `httpclienttest.New(t, client)` when the service uses `httpclient`.
