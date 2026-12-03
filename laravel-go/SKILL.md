---
name: laravel-go
description: "Laravel for Go (beta framework by Laravel, built on net/http): app-file-first workflow, install, dev, verify, config, services, deploy, PHP-to-Go mapping. Use when creating or reviewing Laravel for Go code, when go.mod depends on go.laravel.com, or when deploying a Laravel Go app."
---

# Laravel for Go (beta)

A separate framework on `net/http`, not Laravel PHP. Beta: releases before 1.0 may break APIs and config.

## Rule 0: inside an app, read the app's own files first

Every new app ships `AGENTS.md`, `CLAUDE.md` (contains `@AGENTS.md`), `.agents/skills/*` and docs matching the installed version.

1. Read `AGENTS.md`.
2. Load the matching `.agents/skills/*`: `writing-laravel-go-apps`, `database-and-models`, `validation-and-input`, `auth-and-authorization`, `queues-and-workflows`, `testing-laravel-go-apps`, `inertia-frontend`.
3. Run `.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh`. It prints the docs path for the installed version.
4. Read `<docs>/documentation.md`, then the guide for your feature, before you write code.

Never guess signatures from memory or from Laravel PHP. This skill holds install, dev, verify, deploy facts and the rules agents get wrong.

## Read the reference for the task

| Task | Read |
|---|---|
| Install, CLI PATH, `laravel new`, database or driver switch, dev commands, WebSockets, test flags | [install-dev.md](references/install-dev.md) |
| Root layout, handlers, route files, middleware, packages, explicit registration, Inertia | [structure.md](references/structure.md) |
| `.env`, `APP_ENV`, `config.From`, `configure`, `env.*`, paths, config in tests | [configuration.md](references/configuration.md) |
| Startup order, request flow, middleware order, error rendering, shutdown, where startup code goes | [lifecycle.md](references/lifecycle.md) |
| Routes, params, constraints, `model.FromRoute`, named routes, groups, resources, fallback, limits, timeouts, CORS | [routing.md](references/routing.md) |
| Define, register, exclude, order, settings, proxies, hosts, security headers, rate limits, cache headers | [middleware.md](references/middleware.md) |
| Path, host, headers, negotiation, cookies, `Bind`, query, raw/JSON body, old input, files | [requests.md](references/requests.md) |
| Validation shape, partial fields, `Bail`, rules, database rules, nested, messages, custom rules, authorize | [validation.md](references/validation.md) |
| Handler shape, standard handlers, response builders, redirects, files, streams, testing | [handlers.md](references/handlers.md) |
| Inertia middleware, root view, props, deferred/live props, shared data, forms, flash, SSR, testing | [inertia.md](references/inertia.md) |
| Render views, pass data, htmx fragments, template syntax, layouts, components, helpers, testing | [views.md](references/views.md) |
| Head rendering, defaults, titles, page metadata, Open Graph, icons, structured data | [head.md](references/head.md) |
| Vite dev/build, entry points, static assets, `VITE_` env, CSP, SRI, tests | [vite.md](references/vite.md) |
| Reverb config, channels, payload, channel auth, Echo hooks, `ToOthers`, one-off sends, testing | [broadcasting.md](references/broadcasting.md) |
| `ctx` vs `r`, log values, context values, `laravel.Once`, cancellation, `r.OnFinish`, background work | [context.md](references/context.md) |
| `services.Services`, building clients, what belongs there, import cycles, concurrency, replacing in tests | [services.md](references/services.md) |
| URL generation, route and domain params, assets, current URL, signed URLs | [urls.md](references/urls.md) |
| Sessions, drivers, cookies, encryption, CSRF token, excluding routes, subdomains | [state.md](references/state.md) |
| Debug mode, returning errors, HTTP errors, invalid input, panics, error pages, custom handler | [errors.md](references/errors.md) |
| Logging config, request context, `slog`, Sentry, tracing, redaction, spans, exporters | [observability.md](references/observability.md) |
| Build, server files, env, run, health, deploy order, workers, cron, Laravel Cloud | [deployment.md](references/deployment.md) |

## Critical rules

- Never create a package named `middleware`.
- List jobs, listeners, commands, migrations and feature flags in `All`. A listener missing from `All` fails silently.
- Services must be goroutine-safe.
- A missing secret must not make `services.New` fail.
- Never import `bootstrap` from jobs or handlers.
- `APP_DEBUG=false` in production.
- Never `go func()` with `r`. Use `r.Background`; use a queued job for must-happen work.
- Pass `r`/`ctx` to every query and HTTP call. Never pass `context.Background()`.
- `AllowCredentials` needs explicit `AllowedOrigins`.
- Never validate input into a model struct. Copy allowed fields explicitly.
- Read signed-URL values from the path or query only, never from the body.
- Never put user input in `web.HTML`, and never build file paths from it.
- Never wrap unsanitized user input in `template.HTML`.
- Make session changes before returning a stream.
- `CacheHeaders{Public: true}` only outside the `web` group.
- `GET`, `HEAD` and `OPTIONS` routes must not change data, because CSRF does not check them.
- Report handled errors with `r.Report` or `laravel.Report`, not `slog`.
- Keep secrets out of log lines, URL paths, route params and cache keys, because they are exported to traces as written.
- Hiding a link with `can` is not authorization. Still call `auth.Authorize` in the handler.
- Never put secrets in `VITE_` env vars, because they ship to the browser.
- Inertia props are public. Hide fields with `json:"-"`.
- Live-prop broadcast payloads go to every subscriber. Never include per-user data.
- A channel callback that returns `true` without checking the user lets guests subscribe.
- Presence member info comes from the signed-in user, never from request input.

## Verify before a PR or hand-off

```bash
go test ./...
gofmt -w .
go vet ./...
npm run types:check
npm run check          # fix with: npm run check:fix
```

## PHP to Go

- Composer → Go modules / `go.mod`
- `app/` → packages at the module root
- controllers → handler packages
- `config/*.php` → `.env` plus typed `config.Config` and `configure`
- service container → `services.Services`
- auto-discovery → explicit `All` lists

## Sources

Official docs under `laravel.com/go/docs`:

- Installation
- Development
- Configuration
- Directory Structure
- Deployment
- Request Lifecycle
- Services
- The Context
- Routing
- Handlers
- Middleware
- Requests
- Validation
- Responses
- URL Generation
- Sessions
- Cookies
- CSRF Protection
- Error Handling
- Logging
- Tracing
- Inertia
- Views
- Templates
- Head Metadata
- Asset Bundling (Vite)
- Broadcasting
