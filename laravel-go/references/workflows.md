# Workflows

A workflow is one Go method for a process that spans days: steps, sleeps, waits for people or webhooks. Each step runs once, and its result is saved. The run survives deploys and worker restarts.

## How a run advances

- Each advance is a queued job on your existing workers.
- The worker calls `Handle` from the top. Steps that already ran return their recorded results. The first step that has not run, runs.
- At a sleep, a wait or a retry backoff, the run **suspends**. The call never returns, the job ends, and the next advance is queued for later. No worker sits idle.

## Setup

- Needs a [queue worker](queues.md) on a connection that can delay jobs: `database`, `redis` or `sqs`.
- `workflows/workflows.go`: `var All = []any{OnboardUser{}, ApproveExpense{}}`. Pass it as `Options.Workflows`, next to `Jobs`.
- Add a migration that calls `workflow.CreateTables(ctx)`. It creates `workflow_runs`, `workflow_steps`, `workflow_waits`, `workflow_resumes` and `workflow_attributes`. List it in `migrations.All`.
- `DB_WORKFLOW_CONNECTION` puts the tables on another DB connection.
- `WORKFLOW_STORE` picks the store. The default is `database`, and tests use `memory`. Never use `memory` in production: it loses runs on exit.
- A custom store is registered in `Register`: `app.WorkflowStore("dynamodb", dynamo.NewStore(...))`, then `WORKFLOW_STORE=dynamodb`. Packages register stores the same way.

## Define

```go
type Checkout struct {
	OrderID int64 `json:"order_id"`
}

func (c Checkout) Handle(run *workflow.Run) (Receipt, error) {
	receipt, err := run.Step("charge card", c.chargeCard)
	if err != nil {
		return Receipt{}, err
	}
	if err := run.Do("send receipt", c.sendReceipt(receipt)); err != nil {
		return Receipt{}, err
	}
	return receipt, nil
}
```

- Fields are the input. They are JSON-encoded at start and decoded on every advance. Use `json` tags and plain data such as IDs.
- `Handle` returns `error`, or `(value, error)`. The value is the run's output. An error fails the run.
- Inside a step, reach services and the DB through the step's `ctx` (`services.From(ctx)`). See [services.md](services.md).
- The default name is the package path plus type (`app/workflows.Checkout`). Moving or renaming the type orphans runs. Add `WorkflowName() string` for any workflow you might move.
- `WorkflowOptions() workflow.Options` returns `workflow.Options{Queue: "workflows"}`.
- `Failed(ctx, err) error` runs once after the run fails for good. Its error is reported. To act on every failed run, listen for `workflow.RunFailed`.

## Start

- `id, err := workflow.Start(r, workflows.OnboardUser{UserID: user.ID})` saves the run, queues the first advance, and returns the ID.
- Chain `workflow.OnConnection("redis").OnQueue("workflows").Delay(time.Hour)` before `Start`, or use `DelayUntil(t)`. The connection and queue apply for the whole run.
- Inside `db.Transaction`, the start waits for commit. A rollback means no run.
- Request [context values](context.md), such as the tenant, are restored on every advance.
- `workflow.StartOnce(r, key, wf)` returns `started` with:
  - `started.Outcome`: `workflow.StartedNew`, `workflow.StartedExisting`, or `workflow.StartedOnCommit` inside a transaction (the key is checked at commit).
  - `started.ID`.
  - The key is freed when the run completes, fails or is cancelled.
- Attributes:
  - Set at start: `workflow.Attribute("tenant", "acme")`. Change later with `run.SetAttribute("phase", "shipping")`; a second set replaces.
  - Saved when an advance ends.
  - Filter with `workflow:list --attribute`.
  - Keep values short and free of sensitive data.
- `workflow.PurgeWhenFinished().Start(...)` deletes input, step outputs and output when the run ends.
  - ID, status, attributes and step names/times stay.
  - Input shows `<data deleted>`. `RunInfo.Purged` is true.
  - A purged failed run cannot be retried. Save any output you need from inside a step.

## Steps

- `run.Step(name, func(ctx) (T, error))` runs the function once and saves the result. Later advances return the saved value.
- `run.Do(name, func(ctx) error)` is for steps without a value.
- Results go through JSON on every advance, including the first. Return JSON-safe types.
- Names must be unique in a run. In loops, add an index: `fmt.Sprintf("send reminder %d", day)`.

### Retries and timeouts

- Default: 3 tries, waiting 10s, then 1m. A panic counts as a failed try.
- Override: `run.Step(name, fn, workflow.Tries(5), workflow.Backoff(10*time.Second, time.Minute, 10*time.Minute), workflow.Timeout(30*time.Second))`.
  - The run suspends during backoff.
  - The last wait repeats.
  - A timed-out try fails, and its ctx ends.
- `workflow.RetryAfter(wait, err)` / `workflow.RetryAt(t, err)` replace the backoff for one try. The try still counts.
- `res.RetryAfter(ctx)` from the [HTTP client](http-client.md) reports a wait only for `429`/`503` with `Retry-After`.
- A crash after the work but before the save reruns the step, so make steps safe to repeat.
- `workflow.CurrentStep(ctx).Key` (run ID + step name) stays stable across tries. Use it as an idempotency key. `.Number` is the try number, from 1.

### Permanent failure and compensation

- `return Receipt{}, workflow.Fatal(err)` fails the step at once, for example a declined card.
- Out of tries or `Fatal`: `Step` returns `*workflow.StepFailedError` (step name plus last error). Every later advance returns the same error, so branches stay stable.
- Compensation is plain Go. If `book hotel` fails, run the `cancel flight` step, which is itself retried and recorded.

### Parallel

- `t := run.Go(name, fn)` then `t.Wait()` runs steps concurrently on the worker.
- Wait for every task before the next operation.
- If one task must retry later, the run suspends after the others finish, and their results are kept.
- To fan out across workers, dispatch a [batch](queues.md) inside a step. Its `Then` callback (listed in `jobs.All`) calls `workflow.Resume(ctx, c.Token, true)`. The workflow does `run.WaitFor(token)`.

## Rules for `Handle`

`Handle` reruns from the top, so it must take the same path each time. Violations fail the run with an error that names the rule.

1. Do all I/O inside steps.
2. Branch only on fields and on what steps, sleeps and waits returned. Read time and randomness inside steps. `run.ID()` and `run.StartedAt()` are stable.
3. Unique step and sleep names. Wait for each token once. Do not read one token through two inboxes.
4. Use goroutines only through `run.Go`. Wait for each task before a sleep or `run.NewToken`.

Code after a suspending call does not run in that advance. Deferred funcs in `Handle` still run, so never defer once-only work such as an email.

## Changing a workflow with runs in flight

Steps are matched by name.

| Change | Runs in flight |
|---|---|
| Add a step | Runs it when reached |
| Remove a step | Saved result ignored |
| Rename a step | Runs again under the new name. Never rename a step with side effects. |
| Change a step's type | Fails, unless the saved JSON still decodes |
| Rewrite the flow | Make a new workflow type. Keep the old one until its runs finish. |

## Sleeping

- `run.Sleep(d)` / `run.SleepUntil(t)`. Sleeps are numbered `sleep 1`, `sleep 2`. Name one with `workflow.Named("trial grace period")`.
- Sleeps are delayed jobs. SQS FIFO cannot delay.
- On `sync`, a run stops at its first sleep until a test or `workflow:recover` advances it.

## Waiting and resuming

- `decision, err := run.WaitFor(token)` claims the token. The run owns it until it completes, fails or is cancelled.
- Elsewhere, `workflow.Resume(r, token, value)` returns:
  - `workflow.ResumeDelivered`.
  - `workflow.ResumeNotFound`: no unfinished owner; nothing is stored.
  - `workflow.ResumeOnCommit` inside a transaction.

> SECURITY: a token is an identifier, not a secret. Anyone who reaches the route can resume. Protect the route with a policy or a [signed URL](urls.md). A token like `expenses.42.decision` targets whichever run owns it now, so a stale tab could decide a newer run. Add `run.ID()` to the token to pin one run.

- One unfinished owner per token. A second waiter fails and names the owner. Put record IDs in tokens. Use `StartOnce` for one run per record.
- `value, ok, err := run.WaitWithin(token, 3*24*time.Hour)`. `ok` is false on timeout.
- `workflow.WaitingFor(r, token)` returns the waiting run, for example to check its attributes. It is false if the run claimed the token but has not reached the wait.
- Early resumes: a webhook may arrive before `WaitFor`, and then `Resume` returns `ResumeNotFound`.
  - Claim at start: `workflow.ClaimToken(tok).Start(...)`. Values queue in arrival order. If another run owns the token, start fails with `*workflow.TokenOwnedError`.
  - Or answer the webhook non-2xx on `ResumeNotFound` so the provider retries.
- Typed tokens: `workflow.Token[T]` is a string that names the value type. Write one helper (`func DecisionFor(id int64) workflow.Token[Decision]`) and call it from both the workflow and the handler.
- `run.NewToken[T]()` makes a token from the run ID, for waits reached only by a resume URL.

### Resume URLs

- `workflow.ResumeURL(ctx, token, value, workflow.Expires(3*24*time.Hour))` makes a signed link with a fixed value. Build it inside the step that sends the email.
  - `GET`/`POST` return `202`, or `404` when no unfinished owner exists.
  - `HEAD` resumes nothing, so link checkers cannot approve.
  - A bad or expired signature returns `403`.
- `workflow.WebhookURL(ctx, token)`: a service POSTs JSON, and the body becomes the value.
  - A non-JSON body gets `400`, and the run keeps waiting.
  - A body that does not decode as `T` fails the run.
- Custom page: add `workflow.Through("expenses.decided", "expense", id)`. That route's handler calls `resume, err := workflow.Accept[Decision](r)`.
  - On a bad signature, `Accept` returns an error that renders `403` through `web.Fail`.
  - It gives `resume.Value` and `resume.Outcome`.

> SECURITY: the signature proves the app made the URL, not who opened it. Email link scanners can trigger it. For sensitive approvals, put the route behind `Authenticate`, or link to a page whose form calls `Resume`.

## Inboxes

- `votes := run.Inbox(token)`. Then `vote, err := votes.Next()` or `vote, ok, err := votes.NextWithin(d)`.
  - Values come in arrival order.
  - The first read claims the token, and later values queue, even during steps.
- A timed-out read is recorded, so replays leave the loop at the same point. A late value is not lost: a later read gets it.
- Every resume adds a value, including double clicks. Count distinct senders, not values.
- At most 1,000 reads per run. Hand longer conversations to a new run.
- `ResumeURL`/`WebhookURL` work for inbox tokens too.

## Inspecting and cancelling

- `run, found, err := workflow.Find(r, workflow.RunID(id))`. `RunInfo` encodes as JSON.
  - Fields: `Status`, `Steps` (tries, times), `Output`, `Error`, `Attributes`, `Purged`.
  - `WaitingFor()` lists tokens. `StepInfo.TimedOut` tells a timeout from a resume.
- `cancelled, err := workflow.Cancel(ctx, id, reason)`.
  - A running step finishes, and no new step starts.
  - It dispatches `workflow.RunCancelled`.
  - It returns false if the run is missing or already ended.
- Store the ID on a model: a nullable `uuid`/36-char column plus a field `` OnboardingRunID *workflow.RunID `db:"onboarding_run_id"` ``.

| Command | Does |
|---|---|
| `workflow:list` | Newest first. `--status failed`, `--name`, `--attribute k=v`, `--json` |
| `workflow:show ID` | Input, status, attributes, output/error, per-step tries. `--json` |
| `workflow:retry ID` | Continue a failed run from the failed step, which gets fresh tries |
| `workflow:cancel ID` | `--reason`. Without IDs it uses the filters, `--limit` (50) and asks unless `--force` |
| `workflow:recover` | Queue runs whose wake-up is due but missing |
| `workflow:prune` | Delete runs finished more than 24h ago (`--hours 72`) |

Schedule `workflow:recover` `EveryFiveMinutes()` and `workflow:prune` `Daily()`. See [scheduling.md](scheduling.md).

## Events and tracing

- Events: `workflow.RunCompleted`, `workflow.RunFailed` (after `Failed`; carries `RunID`, `Err`), `workflow.RunCancelled` (`Reason`). See [events.md](events.md).
- Failed runs are reported. Listeners get the run's context values. See [errors.md](errors.md).
- Spans: `workflow <name>` per advance, `step <name>` per try. They carry run ID, step and try.
- An advance queued by a request continues that request's trace. See [observability.md](observability.md).

## Custom store

- Implement `workflow.Store` with these methods: `Create`, `Claim`, `Record`, `Wait`, `StopWaiting`, `Resume`, `Waiting`, `SetAttributes`, `Renew`, `Release`, `Find`, `Entries`, `List`, `Cancel`, `Retry`, `Overdue`, `Prune`.
- The store persists runs and makes 4 operations atomic:
  - claiming a lease with a fresh `workflow.Lease`
  - one unfinished owner per token
  - numbering a token's values
  - matching a wait with a resume
- Writes during an advance must return `workflow.ErrLeaseLost` without mutating anything once the lease is gone. Those writes are `Record`, `Wait`, `StopWaiting`, `SetAttributes`, `Renew` and `Release`.
- `Resume` with no owner stores nothing.
- Verify with `workflowtest.StoreContract(t, t.Context(), store)` against an empty store.

## Testing

Tests use the `memory` store and the `sync` queue. No tables or worker needed.

- `started := workflowtest.New(client)` fakes starts. Assertions:
  - `AssertStarted[T]()` or `AssertStarted(func(w T) bool)`
  - `AssertStartedTimes`, `AssertNotStarted`, `AssertNothingStarted`
  - Narrow it with `workflowtest.Only` / `workflowtest.Except`.
- `run := workflowtest.Start(client, wf)` advances until the run completes or suspends. `client.Travel(d)` then `run.Advance()` wakes it.
- Run asserts are chainable: `AssertSleeping`, `AssertCompleted`, `AssertCompletedWith`, `AssertFailed`, `AssertFailedWith`, `AssertCancelled`, `AssertRetrying`, `AssertStepRan`, `AssertStepNotRan`, `AssertStepTries`.
- `workflowtest.WithStep("charge card", Receipt{...})` replaces a step's output. It records 0 tries, so check with `AssertStepTries("charge card", 0)`.
- Waits: `run.AssertWaitingFor(token)`, then `run.Resume(token, value)`, which resumes and advances. For an inbox, call `Resume` once per value, in order.
- Early resume: `workflowtest.Start(client, wf, workflowtest.ClaimToken(tok))`.
- `WaitWithin` timeout: `client.Travel` past the limit, then `run.Advance()` without a resume.
