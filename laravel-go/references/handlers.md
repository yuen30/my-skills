# Handlers and responses

A handler is `func(r *web.Request) *web.Response`. Related handlers live in one package per resource under `handlers/`, e.g. `handlers/posts` with `posts.Index`, `posts.Show`, `posts.Store`. Routes: [routing.md](routing.md).

## Handler shape

```go
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[NewPost]()
	if err != nil {
		return web.Fail(err) // invalid input: redirect back with errors, or 422 JSON
	}
	post := models.Post{Title: form.Title, Body: form.Body}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}
	return web.RedirectRoute("posts.show", "post", &post)
}
```

- On any error, return `web.Fail(err)`. Laravel renders it and reports server errors. See [errors.md](errors.md).
- Own status: `web.Abort(http.StatusForbidden)`.
- `r` embeds `*http.Request` (`r.Header`, `r.URL`, `r.PathValue`) and is a context. Pass `r` to anything that waits. See [context.md](context.md).
- Laravel reads the body before the handler. Malformed or too-large bodies fail first. Read user, model and input in any order.
- Prefer `r.Validate` and the input methods over `r.FormValue` or decoding `r.Body`. Standard methods hide errors from the user.

| Call | Returns |
|---|---|
| `model.FromRoute[models.Post](r, "post")` | Route model, or error that gives 404 |
| `r.User[models.User]()` | Logged-in user, or nil for a guest |
| `r.Validate[NewPost]()` | Validated body input. See [validation.md](validation.md) |
| `r.Query[PostFilters]()` | Parsed query string. See [requests.md](requests.md) |
| `r.PathValue("post")` | Route parameter as string |
| `r.Session()` | Session, `web` group only. See [state.md](state.md) |
| `services.From(r)` | App services. See [services.md](services.md) |

Middleware use `services.From(r)` too. Functions below handlers take `ctx` and call `services.From(ctx)`. A per-request value (like the user) is not a service.

## Standard handlers

Mount an `http.Handler` with `route.Handle`. It answers every method on its path, still runs route middleware, and leaves the body unread.

```go
route.Handle("/metrics", promhttp.Handler())
route.Handle("POST /webhooks/stripe", webhook) // method prefix, like http.ServeMux
```

Use `route.Handle`, not `route.Post`, for a standard handler: `route.Post` reads a form body first. The app is itself an `http.Handler`: serve `laravel.New`'s value with your own `http.Server`, or mount it in a larger program.

## Response builders

| Call | Sends |
|---|---|
| `web.Text(s)` | Plain text |
| `web.JSON(v)` | JSON by `json` tags. `json:"-"` fields are left out (`User.Password`, `RememberToken`) |
| `web.View(name, data)` | Server-rendered view |
| `web.HTML(s)` | Trusted HTML, unescaped |
| `inertia.Render("Posts/Show", inertia.Props{...})` | Inertia page |
| `web.Created(v)` | JSON with 201 |
| `web.NoContent()` | Empty 204 |

> SECURITY: `web.HTML` sends the string as-is. Never put user values in it.

Chain onto any response:

- `WithStatus(http.StatusAccepted)`.
- `WithHeader(k, v)` replaces a header of the same name, including a view's `Content-Type`. To add a second value, use the `Header` field: `res.Header.Add("Link", next)`.
- `WithCookie(cookie.Forever("theme", "dark"))` and `WithoutCookie("theme")`. See [state.md](state.md).
- `web.Created(post).WithHeader("Location", link)`, with `link` from `urls.Route`. See [urls.md](urls.md).
- Error responses carry headers too: `web.Abort(http.StatusServiceUnavailable).WithHeader("Retry-After", "60")`.

Route-wide caching: `CacheHeaders` middleware. See [middleware.md](middleware.md).

## Redirects

| Call | Goes to |
|---|---|
| `web.Redirect("/home")` | Path or full URL |
| `web.Back()` | Previous page |
| `web.RedirectRoute("posts.show", "post", &post)` | Named route. A model fills its ID or `{post:slug}` column |
| `auth.RedirectIntended("/home")` | Page the guest first asked for, else the path |
| `auth.RedirectIntendedRoute("dashboard")` | Same, falling back to a named route |

- `.WithQuery(url.Values{"tab": {"comments"}}).WithFragment("reply")` gives `/posts/42?tab=comments#reply`.
- Flash: `.With("status", "Profile saved.")`. With Inertia, use `inertia.Flash` instead.
- Field error: `.WithError("coupon", "That coupon has expired.").WithInput()`. `WithErrors(*web.InputError)` after failed validation.
- `With`, `WithInput`, `WithError` and `WithErrors` need the session, so they work only in the `web` group.
- No need to redirect back on invalid input: `web.Fail` with a validation error does it.
- Default 302. Change with `WithStatus(http.StatusSeeOther)` or `http.StatusMovedPermanently`. Inertia turns 302 into 303 after `PUT`, `PATCH` and `DELETE` automatically.

## Files

| Call | Use |
|---|---|
| `web.Download(path, "Q3 Report.pdf")` | Prompt download. `""` keeps the file's name |
| `web.File(path)` | Show inline (image, PDF) |
| `web.DiskFile(disk, path)`, `web.DiskDownload(storage.From(r), path, name)` | File on a storage disk (e.g. S3) |
| `web.Attachment("users.csv", reader)` | Download from any `io.Reader`, streamed. Closes an `httpclient` stream body after |

- `Download` and `File` set `Content-Type` from the extension, answer range and conditional requests, and give 404 when missing. Relative paths resolve against the base path.
- No extension: `.WithHeader("Content-Type", "image/png")`.
- Temp file: `r.OnFinish(func() { os.Remove(path) })`.
- Files in `public/` need no route. Use these for private files after an access check.

> SECURITY: never build a file path from user input such as a raw `r.PathValue`. `..` or a leading `/` can read any file. Use an integer ID (`r.PathInt`), a DB lookup, or a storage disk.

## Streams

| Call | Sends |
|---|---|
| `web.Stream(func(w io.Writer) error)` | Body as written. `text/plain` unless you set `Content-Type` |
| `web.StreamDownload("posts.csv", fn)` | Stream saved as a file |
| `web.StreamJSON(iter)` | JSON array from an iterator such as `LazyByID(r, 500)` |
| `web.JSONStream[T]{Items: iter, Key: "users"}.Response()` | `{"users":[...]}` |
| `web.StreamEvents(func(send func(web.Event) error) error)` | Server-sent events |
| `web.Events(seq)` | Events from an `iter.Seq[web.Event]` that can't fail |
| `web.EventStream{Events, End: &web.Event{...}}.Response()` | Custom final event; `WithoutEndEvent: true` for none |

- Status and headers are sent before your function runs. Check access in the handler first. A returned error is reported and cuts the response short.
- A write fails once the client leaves. Return that error to stop.
- Route timeout covers the handler, not the stream.
- Session is saved before the body. Make session changes before returning the stream.
- Events: an event without `Name` is `update`. String or `[]byte` `Data` goes as-is, else JSON. `web.Partial{View, Data}` renders a view. Stop on `r.Done()`. A final `update` event carries `</stream>`; close a manual `EventSource` on it. A comment goes every 15 seconds while idle.
- Frontend: `useStream`, `useJsonStream` and `useEventStream` from `@laravel/stream-react` or `@laravel/stream-vue`. `useStream` sends `POST`, so register with `route.Post`; it reads `XSRF-TOKEN`.

## Responses of your own

A func returning `*web.Response` is reusable and chainable:

```go
func Accepted(value any) *web.Response { return web.JSON(value).WithStatus(http.StatusAccepted) }
```

## Testing

```go
tests.New(t).Get("/feed").AssertOK().AssertHeader("Content-Type", "application/rss+xml")
tests.New(t).From("/profile").Post("/profile", url.Values{"name": {"Taylor"}}).
	AssertRedirectBack().AssertSessionHas("status", "Profile saved.")
```

The test client reads a stream to its end, so `AssertSee` checks the whole body.
