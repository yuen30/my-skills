# Structure and conventions

Layout and registration for a Laravel for Go app.

## Layout

- Handlers: one package per resource, e.g. `handlers/posts` with `posts.Index`, `posts.Store`. Signature: `func Show(r *web.Request) *web.Response`.
- Reusable actions go in `actions/`.
- Routes:
  - `routes/web.go`: sessions, encrypted cookies, CSRF, Inertia.
  - `routes/api.go`: stateless, automatic `/api` prefix.
  - `routes/channels.go`: broadcast auth.
  - Route func shape: `func Web(route *routing.Router, cfg *config.Config)`.
- Middleware:
  - Never create a package named `middleware`. It clashes with Laravel's `middleware` package.
  - Put middleware in its feature package, e.g. `billing.Subscribed`.
- Packages:
  - Name for what they provide: `billing`, never `util`.
  - Put them at the module root, not under `internal/`.
  - Common: `features/`, `mails/`, `notifications/`, `policies/`.
- `main.go` holds `laravel.Run(bootstrap.Options())`. `tests/tests.go` builds the test app from the same `Options`.

### Explicit registration

Laravel does not scan directories. It runs only what `bootstrap.Options` lists. Add an entry for:

- jobs in `jobs.All`, e.g. `store.FulfillOrder{}` from another package
- listeners in `listeners.All`
- commands in `commands.All`
- migrations in `migrations.All`
- feature flags

Mailables and policies need no listing.

WARNING: a job you forget to list errors on dispatch. A listener you forget to list is never called, and nothing warns you. `laravel make:job` adds the job to `jobs.All` for you.

### Inertia

- `inertia.Render("Welcome", ...)` renders `resources/js/pages/Welcome.tsx`.
- Shared props come from `share` in `bootstrap/app.go`.
- Root view: `resources/views/app.html`. Views are embedded through `resources/resources.go`.

## Services

Shared clients and settings live in `services/services.go` (`Services`, `New`, `From`). Jobs and handlers must not import `bootstrap`: it makes an import cycle. Details: [services.md](services.md).
