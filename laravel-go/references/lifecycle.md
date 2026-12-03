# Request lifecycle

Startup order, request flow, error rendering and shutdown for a Laravel for Go app.

## Startup

- `bootstrap/app.go` has `Options()`, which returns `laravel.Options`. Building the options runs nothing.
- `main.go` runs `laravel.Run(bootstrap.Options())`. `tests.New` in `tests/tests.go` builds the same app.
- Build order is the same when serving and testing:
  1. Configuration: find root, read env and `.env`, run `Configure` if set.
  2. Packages register: each sees the final config, adds routes, middleware, views, migrations, commands.
  3. The app registers: `Register` runs after the packages. Use it for custom stores, mailers, queue connections and OAuth providers, through `app.Env()`.
     - Default middleware is built, packages may change it, then your `Middleware` func runs last.
     - `routes/` files run after the packages' routes.
     - DB, cache, sessions and queue are prepared. The DB connects on the first query.
  4. Checks: an invalid env var, or 2 routes for the same request, stop the app. Laravel lists every problem. `laravel.Run` prints them and exits before serving.
- Then `services.New` runs once. Every request, job and command shares its services.
- No global state. The app lives in the context of each request, job and command, so tests build their own app and run in parallel.

## Run

- `laravel.Run` sets the app logger as the default `slog` logger and copies `.env` into the process env.
- No command name: runs `serve` on `127.0.0.1:8000`. Otherwise runs the named console command with the same config, DB and services.

## Request flow

1. Kernel: wraps `*http.Request` in `web.Request`, trusts `X-Forwarded-*` only from trusted proxies, assigns a request ID, strips a trailing slash, puts the app in the context, answers the health route (e.g. `/up`) before any middleware.
2. Global middleware: security headers, unserved hosts rejected, CORS, form strings trimmed. Runs before routing, so method spoofing can turn a form `POST` into `PUT` or `DELETE`.
3. Router: path matches but method does not: `405`. No route: serve the file from `public/`. No file: the fallback route, or `404`.
4. The route's timeout starts. Then:
   - Group middleware. `web` decrypts cookies, starts the session, checks CSRF. The app adds session auth and Inertia to `web` in `bootstrap/app.go`. `api` is empty by default: no session or cookies.
   - The route's own middleware, e.g. `auth.Authenticate`.
   - The handler. The body is read first, so a malformed or too-large body fails before your code. It returns `*web.Response`.
5. Response goes back through the route middleware in reverse. Each may change status, headers and cookies.
6. Kernel writes the response. The session is already saved, so streams and files send after that. Then `r.OnFinish` funcs run, then the request is logged with status and duration.

## Errors

- `web.Fail(err)` or a panic is rendered as an error response first, so middleware sees a normal `404` or `500`.
- A middleware that fails or panics also becomes an error response. One failing request never takes down the server.

## Shutdown

On `SIGTERM` or Ctrl+C: stop accepting connections, close event streams, wait up to `SERVER_SHUTDOWN_TIMEOUT` (default 20s), run ticks marked `RunOnShutdown`. Details: [deployment.md](deployment.md).

## Where startup code goes

- Packages take part through `Register`: routes, middleware, services, commands, startup checks. A published package reads its settings from env there.
- The app needs no package of its own. `bootstrap/app.go` options have the same hooks: `Configure`, `Register`, `Middleware`, `Services`. They apply after every package. Put app startup code there.
