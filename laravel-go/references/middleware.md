# Middleware

A middleware is a type with `Handle(r *web.Request, next web.Next) *web.Response`. Put it in its feature's package (`billing.Subscribed{}`), never in a package named `middleware`. Body size and time limits are route settings, not middleware. See [routing.md](routing.md).

## Defining

```go
type Subscribed struct{}

func (Subscribed) Handle(r *web.Request, next web.Next) *web.Response {
	user := r.User[models.User]()
	ok, err := store.HasSubscription(r, user.ID)
	if err != nil {
		return web.Fail(err)
	}
	if !ok {
		return web.Redirect("/pricing") // never calls next: handler doesn't run
	}
	return next(r)
}
```

- Reads `r` like a handler: headers, `r.PathValue`, `r.User`, `services.From(r)`.
- Reads the user, so it must run behind `auth.Authenticate`.
- To hand a value to the handler, put it in the context. See [context.md](context.md).
- Body input in middleware: route middleware only. See [requests.md](requests.md).
- Short one as a func: `route.Get(...).Middleware(web.MiddlewareFunc(noIndex))`.
- Code after `next(r)` runs once the response is ready. `next` always returns a response; handler errors are already rendered (`res.Status` may be 404 or 500), so added headers reach error pages too.
- After the response is sent: `r.OnFinish`. See [context.md](context.md).

## Registering

In `bootstrap/app.go`:

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Global.Append(metrics.Timing{}) // end, closest to the handler; Prepend for the start
	m.Web.Append(metrics.Timing{})    // web group
	m.API.Append(apikeys.Required{})  // api group
},
```

The `cfg` argument allows env-only middleware (`if cfg.App.Debug { ... }`).

Routes:

```go
route.Get("/profile", profile.Show).Middleware(auth.Authenticate{})
account := route.Middleware(auth.Authenticate{}) // group
route.Get("/billing", subscriptions.Edit).Middleware(auth.Authenticate{}, auth.RequireVerifiedEmail{}) // runs in listed order
```

Reusable set: a func returning `[]web.Middleware`, passed as `Middleware(subscribers()...)`. No registration needed.

## Excluding

- `.Without(billing.Subscribed{})` on a route, or on a router for a group (`route.Prefix("/webhooks").Without(middleware.ValidateCSRFToken{})`).
- Also removes `web` and `api` group middleware.
- Matches by type: `Without(billing.Plan{})` removes any `billing.Plan`. For a func middleware, convert the same func again: `Without(web.MiddlewareFunc(noIndex))`.
- `Without` cannot exclude a global middleware. Replace or remove it instead.

## Order

1. Global middleware, on every request.
2. `web` or `api` group. Bare routes skip this.
3. Route group middleware, outer before inner.
4. Middleware on the route itself.

Within a step, in the order added. Responses pass back in reverse.

- Global middleware run before routing and before the session. They also run for unmatched requests. They cannot read the current route, the session or the user.
- Route middleware always run after `StartSession` and `auth.Session`. When appending to `web`, append after the `auth.Session` line.
- Check: `laravel route:list --middleware` (excludes globals).

## Middleware with settings

Hold route values in fields:

```go
type Plan struct{ Name string }
// Handle returns web.Abort(http.StatusForbidden) unless the user's plan is m.Name
team.Get("/team/audit-log", auditlog.Index).Middleware(billing.Plan{Name: "enterprise"})
```

List it after `auth.Authenticate`.

## Default middleware

Run in this order. Each is a type in the `middleware` package.

| Middleware | Where | Does |
|---|---|---|
| Trusted proxies | First | Drops `X-Forwarded-*` unless from a trusted proxy |
| `SecurityHeaders` | Global | Security headers |
| `TrustHosts` | Global | Rejects unserved hosts |
| `HandleCORS` | Global | CORS for the API. See [routing.md](routing.md) |
| `SpoofMethods` | Global | `_method` for HTML forms |
| `TrimStrings` | Global | Trims string input, except passwords |
| `ConvertEmptyStrings` | Global | Empty string input becomes `nil` |
| `EncryptCookies` | `web` | Encrypts and decrypts cookies |
| `StartSession` | `web` | Loads and saves the session |
| `ValidateCSRFToken` | `web` | CSRF check. See [state.md](state.md) |

`api` is empty. New apps append `auth.Session` and `inertia.Middleware` to `web`.

```go
m.Replace(middleware.ValidateCSRFToken{Except: []string{"webhooks/*"}})
m.Replace(middleware.TrimStrings{Except: []string{"profile.bio"}}) // dot notation for nested
m.Remove(middleware.ConvertEmptyStrings{})
```

`Replace` keeps the original's place. Both search global, `web` and `api`, and act in each. Your `Middleware` func runs after packages, so it can change package middleware too.

## Trusting proxies

Without a trusted proxy, `r.IP()` is the load balancer and generated URLs start with `http://`.

```go
m.Proxies = []string{"10.0.0.0/8"}
```

`"*"` trusts every proxy; the visitor IP is then the first in `X-Forwarded-For`. Laravel Cloud trusts every proxy unless you list your own.

> WARNING: trust `"*"` only when the load balancer replaces a visitor-sent `X-Forwarded-For`. Otherwise a visitor picks the address that rate limits count.

## Trusting hosts

Production answers only the `APP_URL` host and its subdomains; others get 400. `local` and `testing` skip the check.

```go
m.Replace(middleware.TrustHosts{Hosts: []string{"example.com", "*.example.com", "example.org"}})
```

The list replaces the default, so include the `APP_URL` host. `*.example.com` excludes `example.com` itself.

## Security headers

`X-Frame-Options: SAMEORIGIN` and `X-Content-Type-Options: nosniff` on every response, including errors and `public/` files. A response's own value wins. Remove with `m.Remove(middleware.SecurityHeaders{})` if a CDN adds them.

Embeddable page: move it into groups, then exclude per route.

```go
m.Remove(middleware.SecurityHeaders{})
m.Web.Prepend(middleware.SecurityHeaders{})
m.API.Prepend(middleware.SecurityHeaders{})
// routes/web.go
route.Get("/widget", widget.Show).Without(middleware.SecurityHeaders{})
```

Then `public/` files and unmatched 404 pages lose the headers.

## Rate limiting

```go
route.Post("/messages", messages.Store).Middleware(middleware.ThrottlePerMinute(60)) // 429 over the limit
```

Per-user and multiple limits: rate limiting docs.

## Cache headers

```go
route.Get("/plans", plans.Index).Middleware(middleware.CacheHeaders{Public: true, MaxAge: time.Hour, ETag: true})
```

- Sets `Cache-Control` on successful `GET` and `HEAD` only, so error pages are never cached.
- `Public` allows shared caches; `Private` the browser only. Other fields: `NoStore`, `SharedMaxAge`, and more.
- `ETag` gives an empty 304 to a browser with the current version. The handler still runs.

> WARNING: the `web` group sets cookies. Use `Public` only outside `web` (e.g. the API), and never on a response about the signed-in user.

## Standard middleware

Wrap a `func(http.Handler) http.Handler`:

```go
m.Global.Append(web.WrapMiddleware(headers.Handler))
```

Exclude or remove it by wrapping the same func again: `Without(web.WrapMiddleware(headers.Handler))`. It can change an in-memory body, and headers of file or streamed responses. Standard handlers: [handlers.md](handlers.md).
