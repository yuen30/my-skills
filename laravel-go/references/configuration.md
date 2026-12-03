# Configuration

## Reading config

- Read with `config.From(r)` or `config.From(ctx)`. It returns a typed `config.Config`, e.g. `.App.Env`, compared with `config.Local`, `config.Testing`, `config.Staging`, `config.Production`.
- Config is shared by all requests. Treat it as read-only.
- Route and middleware funcs get `cfg` as 2nd argument, because no context exists yet.

## Own settings

- When an env var is not enough, change config in `configure(cfg *config.Config, env *config.Env)`, set as `laravel.Options{Configure: configure}` in `bootstrap/app.go`. Example: `cfg.Database.Connections["reporting"]`.
- Env readers:
  - `env.String`, `env.Int`, `env.Bool`, each with a fallback
  - `env.List`
  - `env.Require`
  - `env.Value(name, fallback, parser)`, e.g. with `time.ParseDuration`
- An invalid value stops startup and lists every problem.

## Environment

- `APP_ENV` defaults to `production` when unset. Tests always run as `testing`.
- `.env` rules:
  - Quote values with spaces using `"`.
  - `${NAME}` interpolates another variable.
  - Single quotes keep a literal `$`.
  - Never commit it.
  - Variables set by the host override `.env`.

## Paths and tests

- Paths: `config.From(ctx).App.StoragePath(...)` and `.PublicPath(...)`. Set `APP_BASE_PATH` when the binary starts from another directory.
- Per-test env: `tests.New(t, laraveltest.Env(map[string]string{...}))`. `.env.testing` is used when present.
