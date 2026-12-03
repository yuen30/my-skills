# Package development

A Laravel package is an ordinary Go module with a type that implements `laravel.Package`: a `Register(app *laravel.Registrar) error` method. Through `Register` it adds settings, services, routes, views, assets and migrations to every app that installs it. Plain SDK modules need none of this: `go get` them as usual.

```shell
go mod init github.com/example/inspire
go get go.laravel.com
```

```go
type Quotes struct{ all []string }

func New() *Quotes { return &Quotes{} }

func (q *Quotes) Register(app *laravel.Registrar) error {
	// read settings, then add routes, middleware, views, commands...
	return nil
}
```

- `Register` runs at startup, before requests or commands.
- Read settings at the top of `Register` and use them to decide what to add.
- A returned error stops the app from starting.

## Registrar methods

Each mirrors a `laravel.Options` field.

| Method | Adds |
| --- | --- |
| `Env()`, `Config()` | Nothing: the env to read settings from, and the app's final config |
| `Services` | Package services, found through ctx |
| `Web`, `API`, `Bare` | Routes in the web group, the `/api` group, or bare (no prefix, no group middleware) |
| `Channels` | Broadcast channel authorization |
| `Middleware` | Global, web and API middleware |
| `Views`, `ViewFuncs` | View namespaces and view functions |
| `Assets` | Embedded assets at `/vendor/<namespace>/` (no Options counterpart) |
| `Migrations`, `Seeders` | For `migrate` and `db:seed` |
| `Commands`, `Jobs`, `Workflows`, `Schedule` | Commands, queued jobs, workflows, scheduled tasks |
| `Listeners`, `Ticks`, `Features` | Event listeners, ticks, feature flags |
| `Errors`, `LogHandler` | Error reporting and rendering, a log handler |
| `CacheStore`, `SessionStore`, `FeatureStore`, `WorkflowStore` | Custom stores selected by name |
| `Mailer`, `QueueConnection`, `NotificationChannels`, `SlackActions`, `SearchEngine` | Transports, drivers, channels, actions, search engines |

Give a store its own name (like `vault`). Apps select it with the built-in setting (`CACHE_STORE=vault`).

## Installing

```shell
go get github.com/example/inspire
```

```go
// bootstrap/app.go
Packages: []laravel.Package{inspire.New()},
```

- Both steps are required. The module alone adds nothing.
- Local dev: `go work init . ../inspire` in the app directory.
- Packages register in list order. A later package appends its middleware after an earlier one's.
- App options (`Middleware`, `Commands`, `Errors`, ...) apply after every package, so the app may change or remove anything a package adds.
- Tests use the same `bootstrap.Options`, so they install the package too.

## Configuration

```go
func (q *Quotes) Register(app *laravel.Registrar) error {
	env := app.Env()
	cfg := Config{Header: env.Bool("INSPIRE_HEADER", true) /* ... */}
	for _, change := range q.configure {
		change(&cfg)
	}
	q.all = slices.Concat(builtIn, cfg.Quotes)
	return nil
}
```

- `app.Env()` is Laravel's own env: `.env` locally, process env on servers.
- An unparseable value (`INSPIRE_HEADER=maybe`) refuses startup. The error lists it beside Laravel's invalid settings.
- For code-level settings, let `New(configure ...func(cfg *Config))` take change funcs. Apply them after reading env, before use. Apps pass `inspire.New(func(cfg *inspire.Config) {...})`.

## Services

```go
app.Services(q)

func From(ctx context.Context) *Quotes { return laravel.ServicesOf[*Quotes](ctx) }
```

- Jobs cannot use the `Register` value directly: workers rebuild jobs from queued data. They use `From(ctx)`.
- `laravel.ServicesOf` looks up by type. Register a type your package owns. Two packages with the same type refuse startup.
- `From` panics when the app did not list the package. That is a setup bug, not a request bug.
- See [services.md](services.md).

## Routes

```go
app.Web(func(route *routing.Router, cfg *config.Config) {
	route.Get("/inspire", q.Show).Name("inspire")
})
```

- `app.API` adds under `/api`. `app.Bare` skips the prefix and the web group's session and CSRF middleware (webhooks).
- Routes run their group's middleware.
- Prefix route names with the package name (`inspire.page`). Apps link with `urls.Route(r, "inspire.page")`.
- Private or presence channels: `app.Channels(func(channel *routing.Channels) { channel.Private("billing.invoices.{invoice}", ...) })`. Package patterns match before the app's, so prefix them. See [broadcasting.md](broadcasting.md).

## Middleware

```go
if cfg.Header {
	app.Middleware(func(m *laravel.Middleware) { m.Web.Append(AddInspiration{Quotes: q}) })
}
```

- Decide from settings once in `Register`, not per request.
- Apps remove it with `m.Remove(inspire.AddInspiration{})`. See [middleware.md](middleware.md).

## Views and assets

Deployed apps are often a single binary, so embed files.

```go
//go:embed views
var views embed.FS

files, err := fs.Sub(views, "views")
if err != nil { return err }
app.Views("inspire", files)       // render with web.View("inspire::quote", data)
```

- Package views are `html/template` and may use every helper (`csrfField`, `route`, `vendorAsset`). See [views.md](views.md).
- Apps override with `resources/views/vendor/inspire/quote.html`. Start a copy with `laravel vendor:publish inspire quote`.
- Document each view's data, so app copies keep working.
- `app.Assets("inspire", files)` serves embedded files at `/vendor/inspire/<path>`.
- Link with `{{vendorAsset "inspire" "inspire.css"}}`, or `view.VendorAsset(r, "inspire", "inspire.css")` in Go. URLs get a content hash (`?id=...`).
- Apps override assets in `public/vendor/inspire/`.

### Vite builds

- Build before release, commit the built directory (for example `dist`), embed it. Apps then need no Node or Vite.
- Use stable file names (`entryFileNames: 'app.js'`, `assetFileNames: '[name][extname]'`, `cssCodeSplit: false`, `codeSplitting: false`).
- Set `base: '/vendor/<namespace>/'` so relative font and image URLs resolve. Set `publicDir: false`.
- Import CSS from the JS entry.
- Commit `dist` despite `.gitignore` habits. Rebuild before each tag. See [vite.md](vite.md).

## Migrations and seeders

- Keep migrations in a `migrations` package with an `All` var. Register with `app.Migrations(migrations.All...)`.
- `migrate` runs package and app migrations together in name order. `laraveltest.RefreshDatabase` includes them.
- Name with a creation timestamp (`2026_11_11_090000_create_invoices_table`) so they run after their dependencies.
- `app.Seeders(laravel.Seeder{Name: "billing:plans", Run: seedPlans})`. `db:seed` runs package seeders first. Prefix names. An app seeder with the same name replaces it.

## Commands and schedules

- Command `Run` gets a ctx with the app. Give the command fields for package values: `app.Commands(&ListQuotes{quotes: q})`.
- Prefix names (`inspire:list`). An app command with the same name replaces the package's. See [console.md](console.md).
- Recurring work: a queued job plus `app.Schedule(func(ctx context.Context, s *schedule.Schedule) { s.Job(SendDailyQuote{}).DailyAt("08:00") })`.
- Also call `app.Jobs(SendDailyQuote{})`. Without it, dispatching the job returns an error.
- Package scheduled tasks are defined before the app's.

## Feature flags

`app.Features(NewPicker)`. Prefix names (`inspire.new_picker`): a duplicate name refuses startup. See [features.md](features.md).

## Errors

- Give user-facing error types `StatusCode() int` (for example `CardDeclined` returns `http.StatusPaymentRequired`).
- `app.Errors(web.Errors{Ignore: ..., DontFlash: []string{"card.number", "card.cvc"}, Render: ...})` takes the app `Errors` fields.
- The app's `Render` runs first. When it returns `nil`, each package's `Render` runs in turn. See [errors.md](errors.md).

## Logging

```go
app.LogHandler(func(next slog.Handler) slog.Handler {
	return slog.NewMultiHandler(next, t.Handler(slog.LevelError))
})
```

- Always pass records on to `next`, so the app's channels still get them.
- Records carry their ctx: `web.RequestID(ctx)` works. See [observability.md](observability.md).

## Startup checks

- Return an error from `Register` to catch bad config at deploy time. The error names the package type.
- `Register` may run more than once on the same value. Assign settings and lists (`q.all = slices.Concat(...)`). Never append to what an earlier call left.

## Testing

```go
func newApp(t testing.TB, with ...laraveltest.Option) *laraveltest.Client {
	t.Helper()
	with = append([]laraveltest.Option{
		laraveltest.Env(map[string]string{"DATABASE_URL": "sqlite::memory:"}),
		laraveltest.RefreshDatabase,
	}, with...)
	return laraveltest.New(t, laravel.Options{
		Drivers:  []db.Driver{sqlite.Driver},
		Packages: []laravel.Package{inspire.New()},
	}, with...)
}
```

- Tests go in `_test.go` files in package `inspire_test`, so they use only the exported API.
- Extract a helper, not a shared app. Each call builds a fresh app, so tests may use `t.Parallel()`.
- Move `newApp` to `helpers_test.go` as tests grow, or `internal/testapp` across packages.
- Prepend shared options before `with...`, so a test's own options win. Add host routes in `Routes` to test package middleware.
- No `.env` in the package repo: settings use fallbacks. Override per test with `laraveltest.Env(...)`.
- Adjust options per test with `laraveltest.OptionFunc(func(_ testing.TB, options *laravel.Options) {...})`.
- `laraveltest.New` fails the test when startup fails. Test startup checks with `laravel.New(laravel.Options{Config: laraveltest.Config(), Env: config.NewEnv(nil), Packages: ...})` and assert the error.
- Run `go test ./...`.
