# Error handling

A handler that fails returns `web.Fail(err)`. Laravel renders JSON for API clients and an error page for browsers, and logs server failures. Customize it with the `Errors` option in `bootstrap/app.go`.

## Debug mode

- `APP_DEBUG=true`: failure pages show the message, Go type (beneath any `fmt.Errorf` context), source around the failing line, wrapped errors, request headers and route, and the panic stack. JSON adds `error` (type) and `trace` (panic stack).
- `APP_DEBUG=false`: failure messages become "Server Error". Only messages you raised for clients with `web.Abort`/`web.Abortf` reach JSON.
- The full error is always logged. New apps turn debug on in `.env` for local work.
- WARNING: always set `APP_DEBUG=false` in production. The debug page exposes stack traces, queries and file paths.

## Returning errors

- `web.Fail(err)` responds 500 unless the error chooses a status. `model.FromRoute` returns `*db.NotFoundError` (404) for a missing row.
- Only the handler turns an error into a response. Code below it (shared with jobs) returns a plain `error`, e.g. `errors.New`, `fmt.Errorf`. Such errors become 500 failures.

### Your own errors

- No details: a sentinel, `var ErrBelowMinimum = errors.New("...")`. Check it with `errors.Is`.
- Details: a type with `Error()`, e.g. `*DeclinedError{Reason}`. Check it with `errors.As` / `errors.AsType[*billing.DeclinedError](err)`. Both look through wrapped errors.

### Errors with their own status

- Add a `StatusCode() int` method. Every handler that fails with the error then uses that status.
- A sentinel with a status must be a value of an unexported type, because `errors.New` has no methods:

```go
var ErrBelowMinimum = belowMinimum{}
type belowMinimum struct{}
func (belowMinimum) Error() string   { return "The amount is below the minimum." }
func (belowMinimum) StatusCode() int { return http.StatusUnprocessableEntity }
```

- Library errors: wrap at the return site with `web.Fail(&web.Error{Status: http.StatusServiceUnavailable, Err: err})`.

### Errors that build their own response

Implement `web.Responder` with `Respond(r *web.Request) *web.Response`, e.g. redirect browsers to plans and give JSON clients `web.Abort(http.StatusPaymentRequired)`. Inertia apps may render a page here.

### Context

- `fmt.Errorf("loading post %s for editing: %w", id, err)` adds log context.
- The status is kept (a wrapped 404 stays 404), and `errors.Is`/`errors.As` still match.
- Responses show only the message of the error that chose the status, never your context. IDs and tenant names in context are safe.

## HTTP errors

- `web.Abort(http.StatusForbidden)` shows the standard text. `web.Abortf(http.StatusConflict, "The name %q is taken.", name)` shows your message.
- Abort/Abortf return a response, so only handlers and middleware use them. Code below returns `web.Errorf(status, format, ...)`. Handlers pass it to `web.Fail`. Jobs see an ordinary error.
- Headers: `web.Abort(http.StatusServiceUnavailable).WithHeader("Retry-After", "60")`. Below the handler: `&web.Error{Status, Message, Header: http.Header{"Retry-After": {"60"}}}`.
- Reusable permission checks belong in policies.

## Invalid input

`web.Invalid("email", "That email is already invited.")` acts like failed validation: a redirect back with errors and old input, or 422 JSON. See [validation.md](validation.md).

## Failures vs expected outcomes

| Kind | Status | Reported | Message shown |
|---|---|---|---|
| Failure | `5xx` | Logged and passed to `Report` | Hidden outside debug |
| Expected outcome | other (usually `4xx`) | No | JSON includes it; HTML shows the status |

- A status you chose with `web.Abort`, `web.Abortf`, or a `web.Error` without `Err` is not a fault and is not reported, even a 503. Give the cause with `%w` or `Err` to get it reported.
- Report and carry on: `r.Report(err)` in a handler. `laravel.Report(ctx, err)` anywhere with a ctx (job, command, listener, task). Both skip expected outcomes.

### Panics

- A panic in a handler or middleware is recovered, reported as `*web.PanicError` (value and stack), and answered with a 500. Return errors for expected failures; panic only on bugs.
- WARNING: a panic in a goroutine you start yourself is not recovered and kills the process. Use `r.Background` ([context.md](context.md)) or recover yourself.

## Error pages

- JSON goes to requests that expect it and to every `routes/api.go` route, e.g. `{"message": "Not Found"}`. Everyone else gets HTML.
- The JSON message comes from the error that set the status (`web.Abortf`, `web.Errorf`, or a `StatusCode` error's `Error()`). `web.Abort` gives the reason phrase. Failures give "Server Error" unless debug is on or you used Abort/Abortf.
- HTML pages show the status and reason phrase. A 403 shows the error's message, so policy denials can explain. Debug mode shows the debug page for failures.
- Custom pages: views `resources/views/errors/404.html`, with fallbacks `errors/4xx.html` and `errors/5xx.html`. Each view gets a `web.ErrorPage{Status, Title, Message}`.
- Inertia: `ErrorPage: "Error"` on `inertia.Middleware` renders a component instead.

## Customizing the handler

```go
Errors: web.Errors{
	Ignore:    ignoreError,  // func(err error) bool
	Report:    reportError,  // func(ctx context.Context, err error)
	Render:    renderError,  // func(r *web.Request, err error) *web.Response
	Respond:   finishError,  // func(r *web.Request, res *web.Response, err error) *web.Response
	DontFlash: []string{"ssn", "card.number", "card.cvc"},
},
```

- `Report`: send failures to a tracker. In a request, `ctx` is the `*web.Request`. It is also called for errors from `laravel.Report`, commands, jobs and scheduled tasks (no request). A tracker with a `slog` handler (Sentry) needs no `Report` ([observability.md](observability.md)).
- Log lines get `location` (file:line of `web.Fail`/`web.Abort`/`web.Abortf`) and `type` (the Go type), because Go errors carry no stack.
- `Ignore`: return `true` to skip reporting. The response still renders.
- `Render`: called for every error, including unmatched-path 404s, and before an error's own `Respond`. Return `nil` to fall back to the default. Set a status with `WithStatus`, or the response is 200. Show `web.PublicMessage(r, err)`, not `err.Error()`.
- `Respond`: adjusts every rendered error response, e.g. `res.WithHeader("Cache-Control", "no-store")`. Inertia can use it for 419 expired pages.
- `DontFlash`: extra fields kept out of old input (dot notation). `password`, `password_confirmation` and `current_password` are never flashed. This also applies to `WithInput`.
- Packages register via `app.Errors` in `Register`. The app's `Errors` apply after them, so your `Render` runs first and your `Respond` runs last.

### Inspecting

| Function | Returns |
|---|---|
| `web.StatusOf(err)` | The status it responds with, or 500 |
| `web.PublicMessage(r, err)` | The message the user sees |
| `errors.Is(err, billing.ErrBelowMinimum)` | Is or wraps the sentinel |
| `errors.AsType[*billing.DeclinedError](err)` | The underlying typed error |
| `err.Error()` | The whole message, with context |

## Testing

- Responses keep the error they were rendered from.
- `AssertError(billing.ErrBelowMinimum)` checks the rendered error with `errors.Is`. `AssertErrorWhere(func(err *billing.DeclinedError) bool {...})` checks its type and fields.
- `AssertReported(err)` and `AssertNotReported(err)` check reported errors with `errors.Is`. `AssertReportedWhere(func(err *httpclient.ConnectionError) bool {...})` checks by type (includes `r.Report`). `AssertNothingReported()` checks that nothing was reported.
- Errors reported outside a request (e.g. a job run with `client.Attempt`): call `client.AssertReported(...)` on the test client.
- Tests run in debug mode and log to the test, so an unexpected 500 shows its cause in the output.
