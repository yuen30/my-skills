# Routing

Routes map a method and path to a handler. Keep route files a short list; logic goes in handler packages under `handlers/`.

## Route files

```go
func Web(route *routing.Router, cfg *config.Config) {
	route.Get("/users", users.Index)
	route.Get("/users/{user}", users.Show)
	route.Post("/users", users.Store)
}
```

`bootstrap/app.go` wires them:

```go
Routes: laravel.Routes{Web: routes.Web, API: routes.API, Bare: routes.Webhooks, APIPrefix: "/api/v1", Health: "/up"},
```

| Field | Middleware group | Notes |
|---|---|---|
| `Web` | `web`: encrypted cookies, session, CSRF | Browser pages. Start here. |
| `API` | `api`: empty by default, stateless | Prefixed `/api` (or `APIPrefix`). Errors always JSON. Omit if no API. |
| `Bare` | none | No session, CSRF or prefix. For webhooks, e.g. `route.Middleware(stripe.VerifySignature{}).Post("/webhooks/stripe", webhooks.Stripe)`. |

- If `APIPrefix` is not under `/api` (e.g. `/v1`), add its paths to the CORS `Paths` too.
- Route funcs get `cfg`, so register env-only routes with `if cfg.App.Env == config.Local { ... }`.

## Router methods

- `Get`, `Post`, `Put`, `Patch`, `Delete`, `Options`. `Get` also answers `HEAD`.
- `route.Match([]string{http.MethodGet, http.MethodPost}, "/search", search.Show)`; `route.Any(...)` for every method.
- Standard `http.Handler`: `route.Handle` (see the handlers guide, standard handlers).
- `route.Redirect("/here", "/there")` is 302; `PermanentRedirect` is 301. Params carry over: `PermanentRedirect("/blog/{slug...}", "https://blog.example.com/{slug...}")`.
- No-logic pages: `route.View("/about", "about", nil)`, `route.Inertia("/pricing", "Pricing")`. The page component gets only shared props. Need data? Write a handler.
- `laravel route:list`: `--middleware`/`-v`, `--json`, `--path=`, `--name=`, `--handler=`, `--method=`.

## Parameters

- `{name}` fills a whole segment. `/users/user-{id}` is invalid.
- `r.PathValue("comment")` returns a string. `r.PathInt("post")` returns `int64`; on a non-integer its error passed to `web.Fail` gives `404`.
- Wildcard `{path...}` captures the rest including slashes. Last segment only.
- Specificity, not registration order: fixed segment > `{param}` > `{path...}`. Two equally specific matches stop startup and name each file and line.
- WARNING: a wildcard may contain `..`. Open files it names with `os.OpenInRoot`.
- Optional `{year?}`: only at the end. A missing one reads as `""`.

### Constraints

`route.Get("/users/{user}", users.Show).Where("user", routing.Number)`. A mismatch is `404` before middleware runs. A missing optional param is not checked.

| Constraint | Accepts |
|---|---|
| `routing.Number` | digits |
| `routing.Alpha` | letters |
| `routing.AlphaNumeric` | letters and digits |
| `routing.UUID` / `routing.ULID` | UUID / ULID |
| `routing.In(values...)` | listed values |
| `routing.Matches(pattern)` | regexp matching the whole value |

- A constraint is a `func(string) bool`, so your own works.
- Router-level: `route.Prefix("/admin").Where("id", routing.Number)`. A route's own `Where` overrides it.
- `Where` also restricts domain params, e.g. `{account}.example.com`.

### Models

- `post, err := model.FromRoute[models.Post](r, "post")`. Missing or invalid ID returns an error that `web.Fail` turns into `404`. Works in middleware too.
- `/blog/{post:slug}` looks up by another column.
- Nested `/users/{user}/posts/{post}`: find the post through its user, so one user's post never shows under another's URL.

## Named routes

- `.Name("users.show")`. Link with `urls.Route(r, "users.show", "user", 7)`; redirect with `web.RedirectRoute("users.show", "user", 7)`.
- Pass a model (`&post`) for its route key: the ID, its `RouteKeyName` column, or the column the route names.
- Several params: name, value pairs, e.g. `"post", &post, "comment", &comment`.
- Views: `{{route "posts.show" "post" .Post.ID}}`.

## Groups

`Prefix`, `Name`, `Middleware`, `Domain` each return a new router. The original router does not change.

```go
admin := route.Prefix("/admin").Name("admin.").Middleware(auth.Authenticate{})
admin.Get("/users", adminusers.Index).Name("users.index") // admin.users.index
// or: route.Prefix("/admin").Group(func(route *routing.Router) { ... })
```

- Nested groups add the inner prefix after the outer one and run both groups' middleware.
- `Name` adds the prefix exactly as written: end it with `.`.
- Middleware runs in listed order. A route's own middleware runs after the group's.
- `.Without(auth.Authenticate{})` drops a group middleware for one route. It also works on `web`/`api` group middleware and on routers: `route.Without(middleware.ValidateCSRFToken{})`.
- `route.Domain("{account}.example.com")`: a param matches one host label. Domain routes beat non-domain routes; fewer domain params win.
- WARNING: in production only the `APP_URL` host and its subdomains are answered. Another host gets `400` unless it is a trusted host.
- `WithHead(head.Head{Robots: "noindex, nofollow"})` on a group or route. The route's value wins; a handler may call `head.Merge`.

## Resources

```go
route.Resource("photos", routing.Resource{Index: photos.Index, Create: photos.Create, Store: photos.Store,
	Show: photos.Show, Edit: photos.Edit, Update: photos.Update, Destroy: photos.Destroy})
```

| Field | Method | URI | Name |
|---|---|---|---|
| `Index` | GET | `/photos` | `photos.index` |
| `Create` | GET | `/photos/create` | `photos.create` |
| `Store` | POST | `/photos` | `photos.store` |
| `Show` | GET | `/photos/{photo}` | `photos.show` |
| `Edit` | GET | `/photos/{photo}/edit` | `photos.edit` |
| `Update` | PUT/PATCH | `/photos/{photo}` | `photos.update` |
| `Destroy` | DELETE | `/photos/{photo}` | `photos.destroy` |

- Unset fields get no route.
- The param is the singular with dashes as underscores: `blog-posts` gives `{blog_post}`. Override with the `Parameter` field.
- Nested: `route.Prefix("/photos/{photo}").Name("photos.").Resource("comments", ...)` gives `photos.comments.index`. Shallow: keep `Index`/`Store` nested and register `Show`/`Update`/`Destroy` on a top-level `comments` resource.
- `route.Singleton("profile", routing.Singleton{Show, Edit, Update})`: no ID, no `Index`. Can nest under `Prefix("/users/{user}").Name("users.")`.
- Middleware on some actions: register those actions through a different router, e.g. `signedIn.Middleware(auth.RequireVerifiedEmail{}).Resource("photos", routing.Resource{Store: ..., Update: ..., Destroy: ...})`. Names stay conventional.

## Fallback and forms

- `route.Fallback(pages.NotFound)`. New apps end `routes/web.go` with a fallback that returns `web.Abort(http.StatusNotFound)`, so it runs `web` middleware and renders the Inertia error page.
- A fallback handles only paths under its group's prefix.
- A matching file in `public/` is served before the fallback, e.g. `/robots.txt`.
- HTML forms: add `_method` for `PUT`/`PATCH`/`DELETE`. In views, `{{methodField "DELETE"}}` with `{{csrfField}}`. Put `_method` before file inputs. Inertia sends real methods.

## Current route

- `r.Route()` gives `.Name`, `.URI`, `.Handler`, the domain and the methods. `r.RouteIs("admin.*")` matches names.
- Global middleware runs before routing, so `r.Route()` is empty there.

## Limits and timeouts

| Limit | Default | Limits |
|---|---|---|
| `Body` | 2 MiB | JSON or form body |
| `Uploads` | 16 MiB | multipart body with files |
| `Fields` | 1000 | fields in body or query string |
| `Files` | 20 | files in a body |

- Over a limit returns `413`. Raise per route or group: `.Limits(web.Limits{Uploads: 512 << 20})`. `web.NoLimit` removes one. A zero field keeps the existing limit.
- App-wide fields and files: `SERVER_MAX_INPUT_VARS`, `SERVER_MAX_FILE_UPLOADS`.
- Each route has 30s. Over it gives `503` and an error naming the route. `.Timeout(2 * time.Minute)` on a route or group; `0` means no limit. It covers middleware and handler, not sending the response.
- WARNING: the timeout cancels the context but cannot stop your handler. Pass `r` to every query and HTTP call.

## CORS

Default: any origin may call `/api` paths, nothing else. Replace in `bootstrap/app.go`:

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Replace(middleware.HandleCORS{Paths: []string{"api/*"}, AllowedOrigins: []string{"https://app.example.com"}, AllowCredentials: true, MaxAge: time.Hour})
},
```

| Field | Empty means |
|---|---|
| `Paths` | `api/*` |
| `AllowedOrigins` (`*` allowed, e.g. `https://*.example.com`) | every origin, unless `AllowedOriginPatterns` is set |
| `AllowedOriginPatterns` (`[]*regexp.Regexp`) | none |
| `AllowedMethods` / `AllowedHeaders` | all |
| `ExposedHeaders` | none |
| `MaxAge` | browser default |
| `AllowCredentials` | `false` |

- Patterns match any part of the origin. Anchor them: `^https://pr-\d+\.preview\.example\.com$`.
- SECURITY: with `AllowCredentials`, list trusted origins in `AllowedOrigins` or `AllowedOriginPatterns`. Otherwise any site can call your app as the signed-in visitor.

## Health route

`Health: "/up"` answers `GET` with `200` before any middleware, so it needs no session and works on any host. An empty `Health` disables it.
