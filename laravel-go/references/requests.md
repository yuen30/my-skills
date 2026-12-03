# Requests

Every handler and middleware gets `r *web.Request`. It embeds `*http.Request` (`r.Method`, `r.URL`, `r.Header`, `r.PathValue`; pass `r.Request` to a library wanting a standard request) and is a `context.Context`: pass `r` to queries, cache and `ctx` funcs. The body is read before the handler runs. Typed validated input: [validation.md](validation.md).

## Path, host, method

```go
r.URL.Path        // "/users/1"
r.FullURL()       // "https://example.com/users/1?tab=posts"
r.Root()          // "https://example.com"
r.Host            // with port if the URL has one
r.Hostname()      // without port
r.IsSecure()      // HTTPS?
r.IP()            // client IP
r.Is("admin/*")   // path matches any pattern
r.FullURLWithQuery(url.Values{"sort": {"name"}}) // add or replace query params
r.FullURLWithoutQuery("page")
```

Behind a load balancer, `IP`, `Host` and `IsSecure` describe the balancer until you trust it as a proxy. See [middleware.md](middleware.md). Route params (`r.PathValue`, `r.PathInt`, `r.RouteIs`): [routing.md](routing.md).

## Headers

- `r.Header.Get("User-Agent")` gives `""` when missing; `r.Header.Values("Accept")` gives all values; `r.Header` is a standard `http.Header` map.
- `r.BearerToken()` reads `Authorization: Bearer`, `""` when absent.

## Content negotiation

| Call | Returns |
|---|---|
| `r.Accepts("text/csv")` | Client accepts the type |
| `r.Prefers("text/html", "text/markdown")` | Preferred of yours by `Accept` order and quality; `""` if none; first when no `Accept` |
| `r.ExpectsJSON()` | True on every `routes/api.go` route, or when `Accept` prefers JSON. Same check Laravel uses for JSON errors |
| `r.IsPrefetch()` | `Sec-Purpose: prefetch` or `Purpose: prefetch`. Skip side effects like page-view counts |

## Cookies

- `cmp.Or(r.CookieValue("theme"), "light")`: `""` when missing.
- `r.Cookie("theme")` gives `*http.Cookie` or `http.ErrNoCookie`.
- In `web`, values are decrypted. A tampered cookie reads as missing. See [state.md](state.md).

## Body input: Bind

Define a struct with `json` tags. Query params can't bleed into the body.

```go
input, err := r.Bind[newUser]()
if err != nil {
	return web.Fail(err)
}
```

- Form text is coerced to the field type: `age=42` fills `int`, checkbox `on` fills `bool`.
- Nested: `address[city]` fills `Address.City`; `items[0][sku]` fills `Items[0].SKU`.
- Missing fields keep zero values. `r.BindInto(&input)` fills an existing struct.
- Bad type (`age=abc`): invalid input error naming every field, e.g. "The age field must be an integer.". Pass to `web.Fail`: browsers redirect back, others get 422. Custom messages need `r.Validate`.
- Default middleware trim strings (except passwords) and turn empty strings into `nil`, for query and body alike.

## Query string

```go
filters := ProductFilters{Page: 1}
if err := r.QueryInto(&filters); err != nil {
	return web.Fail(err)
}
params, err := r.Query[OAuthCallback]()
```

- Reads only the query string; parses dates, numbers, slices.
- Lenient for optional fields: bad or blank params are dropped and keep the zero (or starting) value.
- A field with `rule.Required` in `Rules()` that is missing, blank or invalid gives a 400 wrapping `*web.InputError`: JSON 400 for APIs, a 400 page for browsers (no redirect).

## Raw body and JSON

- `r.Validate` and `r.Bind` read named fields only. For a top-level array or value: `items, err := r.JSON[[]item]()`. 400 on empty or malformed JSON; `r.Body` stays readable. `r.JSONInto(&dst)` for an existing value.
- `r.Body` holds the exact bytes sent, before trimming. Use it for webhook signatures (`io.ReadAll(r.Body)`).
- Multipart: `r.Body` is empty; files are saved to disk while reading.

## Old input

- Failed validation flashes input to the session; views read it with `old`.
- Handler: `email, ok := r.Session().OldInput("email")`.
- Flash yourself: `web.Back().WithInput()`.
- `password`, `password_confirmation` and `current_password` are never kept.
- Inertia needs no old input.

## Files

Form needs `enctype="multipart/form-data"`. Declare `*web.Upload` (or `[]*web.Upload` for `name="photos[]" multiple`) and read with `r.Validate` or `r.Bind`. A missing file is `nil`.

| Member | Gives |
|---|---|
| `Name` | Browser-sent name, directory removed |
| `Size` | Bytes |
| `ContentType()` | From the file's bytes, e.g. `image/png`; `application/octet-stream` if unknown |
| `Extension()` | From the bytes; `""` if unknown |
| `Open()` | Reader for the temp file |
| `Path()` | Temp file path, for libraries that take a name |
| `Store(r, storage.Use("public"), "avatars")` | Saves with a random name; returns the disk path |
| `StoreAs(r, disk, "avatars", "profile.png")` | Saves with your name |

> WARNING: never trust `Name` to decide what a file is, and never use it as a path. Decide from `ContentType`.

- Temp files are deleted after the response. `Store` before the handler returns.
- Validate type and size with file rules. See [validation.md](validation.md).
- Defaults: 16 MiB per upload form, 20 files. Raise per route with `.Limits(web.Limits{Uploads: 100 << 20})`; more files via `SERVER_MAX_FILE_UPLOADS`. Over the limit: 413 before the handler. See [routing.md](routing.md).
- Large CSV: `Open` and read row by row. Reject bad input with `web.Abortf(http.StatusUnprocessableEntity, ...)`.

## Input in middleware

- Route middleware read input with the same methods. The first `r.Bind` or `r.Validate` reads the body.
- Never read body input in a global middleware: it runs before route request limits, so every route would get the defaults.
- To normalize input globally without loading the body, use `r.Transform`:

```go
r.Transform(func(key string, value any) any {
	if s, ok := value.(string); ok && key == "email" {
		return strings.ToLower(s)
	}
	return value
})
```

It runs on input so far and again on body fields once read. `TrimStrings` and `ConvertEmptyStrings` work this way. For specific struct fields, use the `transform:"lowercase"` / `"uppercase"` tag instead. See [validation.md](validation.md).
