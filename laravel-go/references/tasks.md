# Concurrency and Tasks

Prefer the `task` package to a bare `go`. Each function gets a ctx that carries the caller's app, logged-in user and trace, so queries, cache, HTTP client and logging work. A panic comes back as an error that responds `500`. A panic in your own goroutine ends the process. See [context.md](context.md).

## Run work concurrently

```go
var users, orders int
err := task.Run(r,
	func(ctx context.Context) (err error) { users, err = db.Table("users").Count(ctx); return err },
	func(ctx context.Context) (err error) { orders, err = db.Table("orders").Count(ctx); return err },
)
```

- Pass each function's `ctx` to its work, not `r`.
- On the first error, `Run` returns it and ends the other contexts, so in-flight queries stop.

| Function | Use |
|---|---|
| `task.Both(r, f1, f2)` | Two functions with values: `users, orders, err := task.Both(...)`. |
| `task.NewGroup(r)` + `g.Go(fn)` + `g.Wait()` | Tasks decided at run time (loops, conditions). |
| `task.First(r, fns...)` | Race. The first to return wins, even with an error. Losers' contexts end, results dropped, no wait. Check `ctx` in your own functions. |
| `task.Map(r, items, limit, fn)` | At most `limit` calls at once. Results in item order. First error stops new calls and cancels the rest. |
| `task.Each(r, items, limit, fn)` | Like `Map` without results. |

## Time limits and pauses

- `task.Timeout(r, 3*time.Second, fn)`: the ctx ends at the limit. It returns `*task.TimeoutError` if the limit passes first, even when `fn` ignores ctx. Through `web.Fail` it responds `504`.
- Fallback: `if _, ok := errors.AsType[*task.TimeoutError](err); ok { /* use cached value */ }`.
- `task.Sleep(ctx, d)`: unlike `time.Sleep`, it returns early with an error when ctx ends (visitor leaves, shutdown).

## Background work

```go
r.Background(func(ctx context.Context) error { return notifyWebhook(ctx, id) })
```

- Starts at once. The handler returns without waiting.
- The ctx carries the app, but not the request's cancellation or transaction. Inside a transaction, work starts after commit, so a rollback never notifies.
- Read request data before starting. Body and uploads are gone once the handler returns.
- Errors and panics are reported like a handler's (see [errors.md](errors.md)). Graceful shutdown waits up to `SERVER_SHUTDOWN_TIMEOUT`.
- Commands, jobs and scheduled tasks use `laravel.Background(ctx, fn)`. A command waits for it before exit. See [console.md](console.md).

> WARNING: background work is not a queue. Nothing retries it, and a crash loses unfinished work. Charging a card or sending a receipt needs a queued job.

## Starting a task

```go
orders := task.Go(r, db.Table("orders").Count) // method value is already func(ctx)
users, err := db.Table("users").Count(r)
orderCount, err := orders.Wait()
```

- `Wait` returns the function's error, or its panic as an error.
- A task's error is not reported automatically. Return it or report it yourself.
- The ctx ends with the request. Without `Wait` it still runs, but shutdown does not wait for it. Use background work for that.

## Tasks in a transaction

Inside `db.Transaction` or a `RefreshDatabase` test, task functions still run at once. Their queries take turns on the transaction's connection, while other work (HTTP calls) runs in parallel. So `task.Run` handlers behave the same in tests.

## Ticks

A tick runs a function at an interval inside each server process and queue worker, e.g. flushing in-memory view counts.

```go
Ticks: []laravel.Tick{{
	Name: "flush-view-counts", Every: 10 * time.Second,
	When: func(host laravel.Host) bool { return host.IsServer() },
	Run:  flushViewCounts, RunOnShutdown: true,
}},
```

| Field | Effect |
|---|---|
| `Name` | Unique name for log lines and tests. Required. |
| `Every` | Interval, counted from when the previous run finishes. Runs never overlap. |
| `Run` | `func(ctx) error`. ctx carries the app, services and config. |
| `Immediately` | First run at process start, not one interval later. |
| `Jitter` | Random offset up to this much. Must be shorter than `Every`. |
| `RunOnShutdown` | One final run after in-flight requests, jobs and background work finish. |
| `When` | Runs only on hosts where the function returns `true`. Called before each tick. |

- Errors and panics are reported. The next tick runs as usual.
- Ticks run in `serve`, `queue:work`, and long-running commands with `WithTicks() bool` returning `true`. Not in other commands, the scheduler, or tests.
- Packages add ticks with `app.Ticks` in `Register`.

> NOTE: every matching process runs every tick. For once-across-servers work, or a time of day, use the scheduler.

### Hosts

- `host.IsServer()`: the HTTP server.
- `host.IsWorker()`: `queue:work`, with `host.Connection` and `host.Queues`.
- `host.IsCommand()`: a long-running command with ticks, with `host.Command`.
- Anywhere: `host, ok := laravel.CurrentHost(ctx)`. `ok` is `false` in one-off commands and tests.

### Testing ticks

Tests do not run ticks on a timer. Call `client.Tick("flush-view-counts")`, then assert. With `RefreshDatabase`, the tick's queries run in the client's transaction.
