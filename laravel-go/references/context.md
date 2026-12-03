# The context

Every request and command runs in a standard `context.Context` that carries the app and that run's values. In a handler, `r` is the context (`r` is what `r.Context()` returns).

## Pass ctx, not the request

- Laravel functions read what they need from the context: `config.From`, `urls.Route`, `services.From`.
- Give your own functions `ctx context.Context` as the first parameter, not `*web.Request`. A ctx function also runs from a job, command or test. Read request input, session and route in the handler and pass the values on.
- You may pass `r` to any Go library that takes a context.

| Code | Gets |
|---|---|
| Handler, middleware | `r` |
| Queued job, listener, command, scheduled task | its own `ctx` |
| Test | `client.Context()` |

- Jobs, commands and scheduled tasks have no logged-in user. Give a job the user as a model field.
- `context.Background()` or `t.Context()` do not carry the app. Laravel functions panic and name the function and the context to pass instead, e.g. `urls.Route needs the application's context, but ctx doesn't carry it`.
- Code that holds the app outside these places (your own `main`) uses `app.Context(ctx)`.

## Log values

Add values that every log line of the request should carry, e.g. in a middleware:

```go
return next(r.WithContext(log.With(r, "tenant", tenant)))
```

- `log.With` returns a new context, like `context.WithValue`. Adding a key again replaces it.
- Log with `slog` context functions, e.g. `slog.InfoContext(ctx, "Order placed.", "order", order.ID)`, so lines carry the values plus the request ID.
- `log.Value(ctx, "tenant")` reads a value back with an ok flag. `log.Without` removes a key.
- A queued job starts with the dispatching context's log values. Error reports carry them; a report hook reads them with `log.Attrs(r)`.
- Hidden values travel to jobs but not into log lines: `log.WithHidden(ctx, "impersonator", admin.ID)`, read with `log.Hidden[int64](ctx, "impersonator")`, remove with `log.WithoutHidden`. Jobs get them as JSON, so name a type the JSON decodes into.

## Values of your own

For request-wide values (e.g. the team a subdomain names), use `context.WithValue` with a key private to one package, plus a reader:

```go
type contextKey struct{}

func FromContext(ctx context.Context) (models.Team, bool) {
	team, ok := ctx.Value(contextKey{}).(models.Team)
	return team, ok
}
```

The package's middleware sets it with `next(r.WithContext(ctx))`. Use the context only for values that describe the whole request. When one function needs a value, pass it as an argument.

## Memoizing with Once

```go
var UserCount = laravel.Once(func(ctx context.Context) (int, error) {
	return model.Query[User]().Count(ctx)
})

var FindUser = laravel.OnceFor(func(ctx context.Context, id int64) (User, error) {
	return model.Find[User](ctx, id)
})
```

- Runs once per request (or job attempt, command, scheduled run), even across goroutines. Call as `models.UserCount(r)`.
- An error is remembered like any result. A panic, or a failure because the context ended, is not.
- All callers share the result. Do not mutate a returned pointer, slice or map; copy it first.
- `OnceFor` keeps one result per argument. The argument must be comparable with `==`: pass `user.ID`, not a `User`.

## When a request ends

Laravel cancels the request context when the visitor leaves, the route timeout passes, shutdown reaches its deadline, or the response is sent. Timeout and shutdown answer `503`.

- Cancellation does not stop your handler. It stops work that watches the context. Pass `r` to every query and HTTP call; the failure is not reported.
- A compute-only loop never sees it. Check `r.Err()` each pass in long loops and return `web.Fail(err)`.

## After the response

- `r.OnFinish(func() { os.Remove(path) })` runs once the response is sent, on success or failure. The context has ended and the connection stays busy, so keep it to quick cleanup.

## Background work

Never start a bare `go` goroutine with `r`: its queries fail once the response is sent, and a panic ends the whole app. Use `r.Background`:

```go
r.Background(func(ctx context.Context) error {
	return webhooks.OrderShipped(ctx, order.ID)
})
```

- Pass the work's `ctx`, not `r`. It carries the app and your added values, shares `Once` results, and does not end with the response.
- Inside a transaction, it starts after commit; a rollback discards it.
- Read what it needs from the request first. Laravel closes the body and removes uploaded files when the handler returns.
- Errors and panics are reported. Shutdown waits for it up to `SERVER_SHUTDOWN_TIMEOUT`. In tests, the request returns only after its background work finishes.
- From a command, job or scheduled task, use `laravel.Background(ctx, func(ctx context.Context) error { ... })`. A command waits for it before exit.
- For results later in the handler or parallel operations, see the concurrency and tasks guide.

WARNING: background work is not a queue. Nothing retries it, and a crash or a deploy past the shutdown timeout loses it. For work that must happen (charging a card, sending a receipt), dispatch a queued job.
