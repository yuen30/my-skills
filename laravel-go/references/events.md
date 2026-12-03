# Events

An event is a plain struct. A listener is `func(ctx, event) error`. Listeners go in `listeners.All`. Code dispatches with `event.Dispatch`. Models also dispatch model events (`model.Created[T]`, `model.Updated[T]`). For pushing events to browsers, see [broadcasting.md](broadcasting.md).

## Events

```go
// events/order_placed.go
type OrderPlaced struct {
	OrderID int64
	Email   string
	Total   int64
}
```

- No methods or tags needed.
- Copy IDs and values into the event. Never put `*web.Request` in it, so commands and tests can dispatch it too.

## Listeners

```go
func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	return mail.To(mail.Addr(e.Email)).Send(ctx, mails.OrderReceipt{OrderID: e.OrderID})
}
```

- `ctx` reaches the DB, `config.From(ctx)` and `services.From(ctx)` (see [services.md](services.md)).
- The listener gets the dispatch ctx, so during a request `auth.User` returns the logged-in user.

### Registering

```go
// listeners/listeners.go
var All = []laravel.Listener{
	laravel.Listen(SendReceipt),
	laravel.Listen(RecordAuditEntry),
}
```

- `laravel.Listen` takes the event type from the func's second argument.
- A listener runs only once it is registered. A missing entry fails silently.
- Listeners of one event run one after another, in list order.
- Interface event type: the listener receives every event that implements it (for example `Auditable` with `AuditEntry() string`).
- `any` event type: receives every event.
- Packages register with `app.Listeners(laravel.Listen(...))` in `Register`. Package listeners run before the app's listeners for the same event.

## Dispatching

```go
err := event.Dispatch(ctx, events.OrderPlaced{OrderID: order.ID, Email: customer.Email, Total: total})
```

- Sync: runs every listener in order, returns when all finish.
- A handler passes `r`. A command or job passes its `ctx`.
- First listener error stops the rest. `Dispatch` returns that error. `web.Fail(err)` then gives an error response (see [errors.md](errors.md)).
- Work already saved and a failing side effect should not fail the request: `laravel.Report(ctx, err)` and carry on.

### Background

```go
placed := events.OrderPlaced{...}
laravel.Background(ctx, func(ctx context.Context) error {
	return event.Dispatch(ctx, placed)
})
```

- In a handler, use `r.Background`. Errors are reported, since nobody waits.
- Inside a transaction it starts after commit. A rollback discards it.
- Shutdown waits up to `SERVER_SHUTDOWN_TIMEOUT`. See [tasks.md](tasks.md).

> WARNING: background work lives only in memory and is never retried. A crash or restart loses it. Use a queued listener for must-happen work.

## Queued listeners

Two parts: a job (fields plus `Handle`) and a func that builds the job from the event.

```go
type SendReceipt struct {
	OrderID int64
	Email   string
}

func QueueReceipt(e events.OrderPlaced) SendReceipt {
	return SendReceipt{OrderID: e.OrderID, Email: e.Email}
}

func (j SendReceipt) Handle(ctx context.Context) error { ... }

var All = []laravel.Listener{laravel.ListenQueued(QueueReceipt)}
```

- Dispatch pushes the job. A queue worker runs it. Other listeners still run in the dispatch.
- Laravel adds the job type to the queue's jobs. Do not list it in `jobs.All`.
- Inside a transaction, the push happens after commit.
- Job fields are stored as JSON: copy IDs and values. A model field (`queue:"model"`) is reloaded before `Handle`. A deleted row deletes the job, unless `FailWhenMissingModels` is set.
- `Handle` may release, delete or fail its run like any job.
- Per-registration: `laravel.ListenQueued(QueueReceipt).Connection("redis").Delay(10 * time.Minute)`.
- The stored name is the type name (`app/listeners.SendReceipt`). Before you rename or move it, add a `JobName` method that returns the old name.

### Job methods

| Method | Purpose |
| --- | --- |
| `Handle(ctx) error` | The work, on the worker |
| `Failed(ctx, err) error` | Cleanup when the job fails for good |
| `ShouldQueue() bool` | `false` skips the push. Runs before the push |
| `JobOptions() queue.Options` | `Queue`, `Tries`, `Backoff`, timeout, debouncing |
| `Middleware() []queue.Middleware` | Job middleware around `Handle` |
| `DebounceID() string` | Groups debounced runs |

### Debouncing

Handle only the last of a burst (for example `model.Updated[models.User]`):

```go
func (SendProfileUpdatedEmail) JobOptions() queue.Options {
	return queue.Options{DebounceFor: time.Minute, MaxWait: 5 * time.Minute}
}
func (j SendProfileUpdatedEmail) DebounceID() string { return strconv.FormatInt(j.User.ID, 10) }
```

- Without `DebounceID`, every job of the type replaces the earlier ones across all users.
- `MaxWait` caps the wait when events keep coming.
- Tracked in the default cache store. Use a store all servers share (`database` or `redis`). See [cache.md](cache.md).

## Database transactions

- Events dispatched inside `db.Transaction` wait for the outermost commit. A rollback discards them.
- Inside the tx, `Dispatch` returns `nil` at once.
- A held listener that fails after commit: `db.Transaction` reports the error and returns `nil`.
- Dispatch with the `ctx` that `db.Transaction` passes. A ctx from outside (like `r`) is not in the tx and runs listeners before commit.
- Outside a tx, listeners run immediately.

### Running in the transaction

- `laravel.ListenAtDispatch(ReserveStock)`: runs at dispatch, with the tx ctx. Its writes commit or roll back with the tx. Its error fails `Dispatch`. Return it to roll back.
- Other listeners of the event still wait for commit.
- Keep these fast: the tx holds row locks while they run.
- Event method `AtDispatch() bool` returning `true`: every listener of that event runs at dispatch, including `laravel.Listen` ones.

## Testing

```go
client := tests.New(t)
user := client.Create(factories.User)  // create rows before the fake
dispatched := eventtest.New(client)
// ... make the request ...
dispatched.AssertDispatched[events.OrderPlaced]()
dispatched.AssertDispatched(func(e events.OrderPlaced) bool { return e.Total == 2500 })
dispatched.AssertDispatchedTimes[events.OrderPlaced](1)
```

- The fake records events and does not run listeners.
- Also: `AssertNotDispatched` (type or match func), `AssertNothingDispatched()`, `dispatched.Dispatched[T]()` (in order).
- The fake records model events too, so create test rows before you install it.
- Partial: `eventtest.New(client, eventtest.Only(events.OrderPlaced{}))` or `eventtest.Except(...)`.
- One listener: call it with `client.Context()`. Queries hit the test DB and client fakes apply.
- With `RefreshDatabase`, after-commit listeners still run when the app's own tx commits.
- Queued listeners: use `queuetest.New(client)` and `queued.AssertPushed(func(job queuetest.Job[listeners.SendReceipt]) bool {...})`. Do not install the event fake too: it blocks listeners, so nothing is pushed.
- Job work: `client.Attempt(listeners.QueueReceipt(evt)).AssertSucceeded()`.
