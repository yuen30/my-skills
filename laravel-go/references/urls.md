# URL generation

The `urls` package builds absolute URLs to named routes and paths, and signs URLs against tampering.

## Context and host

- Every `urls` function takes a `context.Context` first.
- In a request, pass `r`. URLs use the scheme and host the request arrived with.
- In a job or command, pass its `ctx`. URLs use `APP_URL`. Set `APP_URL` in production, or job links point to `http://localhost`.

## Routes

```go
link, err := urls.Route(r, "users.show", "user", 1) // "http://example.com/users/1"
```

- Pass params after the name as name/value pairs. A route with no params takes only its name.
- A param that matches no `{placeholder}` goes to the query string: `urls.Route(r, "users.show", "user", 1, "tab", "posts")` gives `/users/1?tab=posts`.
- Build params at runtime with a `urls.Params` map in place of the pairs: `urls.Route(r, "users.index", urls.Params{"page": 2})`.
- Optional trailing params: leave them out or pass `""`. You may forward `r.PathValue(...)` values directly.
- `urls.Route` errors when the name is unknown or a required param is missing. `web.Fail(err)` gives a 500 and reports it.
- In a template: `{{route "users.show" "user" .ID}}`. To redirect: `web.RedirectRoute`, same params.

### Domain params

Routes in a domain group get their host from the domain. Always pass domain params explicitly. Laravel never takes them from the current request:

```go
urls.Route(r, "users.show", "account", "acme", "user", 42) // "http://acme.example.com/users/42"
```

### Models and your own types

- Pass a model or a pointer to it. Laravel fills the param with the ID, the column `RouteKeyName` returns, or the column the placeholder names (`{post:slug}`).
- Strings, integers and UUIDs work as-is (formatted like `fmt.Sprint`).
- Your own type (e.g. a category enum): give it a `String()` method that returns the URL text.

## Paths and assets

- `urls.To(r, "/about")` prepends scheme and host. A full URL comes back unchanged.
- Package assets: `view.VendorAsset(r, "inspire", "inspire.css")`. It appends a file hash to the query string for cache busting.

## Current URL

- `r.FullURL()`, `r.URL.Path`.
- `r.Session().PreviousURL()` returns the last page visited, or `""`.
- Query variants: see [requests.md](requests.md).

## Signed URLs

```go
link, err := urls.SignedRoute(r, "unsubscribe", "user", 1)
download, err := urls.TemporarySignedRoute(r, "invoices.download", 30*time.Minute, "invoice", 42)
payment, err := urls.TemporarySignedRouteUntil(r, "invoices.pay", invoice.DueAt, "invoice", invoice.ID)
```

- Same params as `urls.Route`. Signing uses `APP_KEY` and fails without it.
- `signature` and `expires` are reserved query names. Do not use them for your own params.

### Validating

```go
route.Get("/unsubscribe/{user}", newsletter.Unsubscribe).
	Name("unsubscribe").
	Middleware(middleware.ValidateSignature{})
```

- `ValidateSignature` answers 403 for a missing, invalid or expired signature.
- Manual check in a handler: `r.HasValidSignature()`.
- SECURITY: the signature covers the URL, not the body. Read signed values from `r.PathValue` or `r.Query` only. Never read them from `r.Validate` or `r.Bind`.
- Tracking params (e.g. `utm_source`) break signatures. Allow them on one route with `ValidateSignature{Ignore: []string{"utm_source"}}`, or app-wide with `APP_SIGNED_URL_IGNORE=utm_source,utm_campaign,fbclid`. `r.HasValidSignature` honours both.
- Ignored params are not signed. Anyone can change them, so never trust their values.
- Behind a TLS-terminating load balancer, trust the proxy ([middleware.md](middleware.md)). Otherwise requests look like `http` and URLs signed for `https` fail.

### Invalid signatures

- Default: a 403 page, "This link has expired" or "Invalid signature".
- The error wraps `urls.ErrExpired` or `urls.ErrInvalidSignature`. Tell them apart with `errors.Is`.
- Custom response: a `Render` func in `Errors` ([errors.md](errors.md)). Return `nil` for every other error.

```go
func renderError(r *web.Request, err error) *web.Response {
	if errors.Is(err, urls.ErrExpired) {
		return web.Text("This link has expired. Please request a new one.").WithStatus(http.StatusForbidden)
	}
	return nil
}
```
