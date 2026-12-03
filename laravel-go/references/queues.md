# Queues

Defer slow work as a job. A separate `laravel queue:work` process runs it. One API across database, Redis, SQS and Laravel Cloud. For quick work you can afford to lose in a crash, use `r.Background` instead (see [tasks.md](tasks.md)). Mail and notifications have `Queue` in place of `Send`. Queued listeners: see [events.md](events.md).

**Connection** = backend that keeps jobs (DB, Redis). **Queue** = named list on a connection. Jobs go to the `default` queue unless set. Workers drain queues in priority order: `laravel queue:work --queue=high,default`.

## Configuration

| Variable | Sets | Default |
|---|---|---|
| `QUEUE_CONNECTION` | Default connection | `database`, or `sync` without `DATABASE_URL` |
| `DB_QUEUE_CONNECTION`, `DB_QUEUE_TABLE`, `DB_QUEUE` | `database` connection's DB, table, default queue | default DB, `jobs`, `default` |
| `REDIS_QUEUE_CONNECTION`, `REDIS_QUEUE` | `redis` connection's Redis connection, default queue | `default`, `default` |
| `DB_QUEUE_FAILED_CONNECTION`, `DB_QUEUE_FAILED_TABLE` | Failed jobs store | default DB, `failed_jobs` |

| Driver | Behavior |
|---|---|
| `database` | Table on a DB connection |
| `redis` | Redis |
| `sqs` | Amazon SQS |
| `cloud` | Laravel Cloud managed queues |
| `sync` | Runs on dispatch, in-process; dispatch returns its error. Default in tests. |
| `discard` | Drops jobs. `QUEUE_CONNECTION=discard` turns queued work off. |

- **Tables:** `queue.CreateTables(ctx)` in the `create_jobs_table` migration creates `jobs`, `failed_jobs`, `job_batches`, `job_batch_jobs`. Run `laravel migrate` before dispatching. Failed jobs go to `failed_jobs` for every driver except Cloud. Keep the table unless `cfg.Queue.Failed.Discard = true` in `configure`.
- **Redis:** uses the `default` Redis connection (DB 0). Keep jobs in a different DB from the cache: a cache flush wipes its whole DB (see [cache.md](cache.md)). If `REDIS_URL` names a DB, both share it, so add a `cfg.Redis.Connections["queues"]` and set `REDIS_QUEUE_CONNECTION`. Queue keys have no prefix: one Redis server/DB per app. `BlockFor` on `cfg.Queue.Connections["redis"]` makes idle workers wait on Redis instead of sleeping.
- **SQS:** `QUEUE_CONNECTION=sqs`. Env: `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`/`AWS_SESSION_TOKEN` (else default credential chain), `SQS_PREFIX`, `SQS_SUFFIX`, `SQS_QUEUE`, `AWS_ENDPOINT_URL_SQS`, `SQS_OVERFLOW_ENABLED`, `SQS_OVERFLOW_STORE`. Laravel does not create queues: create them in AWS and set receive wait time (up to 20s) for long polling. Delays beyond 15 min work.
  - FIFO: name ends `.fifo` (suffix goes before `.fifo`). `OnGroup(...)` sets the message group, else one shared group. Duplicate dedup IDs within 5 min are dropped; default ID is unique per dispatch. `DeduplicationID(...)` to dedupe; a chain gives it to its first job; `Bulk`/multi-job batch with it fails. FIFO has no per-message delays. Other drivers ignore both.
  - Messages max 1 MiB. Larger fails unless `SQS_OVERFLOW_ENABLED=true`, which stores payloads in a shared cache store.
- **Cloud:** preconfigured `cloud` connection; `QUEUE_CONNECTION=cloud`. Backed by SQS (FIFO, overflow via `CLOUD_QUEUE_OVERFLOW_ENABLED`/`CLOUD_QUEUE_OVERFLOW_STORE`). Failed jobs live in the Cloud dashboard, not `failed_jobs`.
- **Own connection:** `cfg.Queue.Connections["reports"] = config.QueueConnection{Driver: "database", Connection: "reporting", Table: "report_jobs", Queue: "reports"}` in `configure`.

## Jobs

Struct with `Handle(ctx context.Context) error`. Lives in `jobs`, listed in `jobs.All` (`var All = []any{ProcessPodcast{}}`) so workers find the type. `laravel make:job ProcessPodcast` writes it and adds it. `laravel make:job store.FulfillOrder` puts it in `store` to avoid an import cycle.

- Exported fields stored as JSON. Plain data or models only, no connections or open files. `json` tag renames, `json:"-"` omits.
- `nil` = success, error = failed attempt.
- `ctx` carries the app (DB, cache, queue, config) plus the dispatcher's log values. No request, session or user.
- **Models:** tag `queue:"model"` (or `queue:"model,connection=reporting"`). Stores only the ID; worker reloads before `Handle`. Pointer may be nil; slice stores each ID. Dispatching an unsaved model fails. Relationships not stored: `model.Load(ctx, &j.User, "posts")`.
  - Row gone: worker deletes the job without running it, logs at `INFO`, outcome `queue.MissingModels`. Slice: missing rows dropped. In a chain, the rest does not run and `Catch` is not called. In a batch, counts as skipped.
  - `queue.Options{FailWhenMissingModels: true}` fails permanently with `*queue.MissingModelsError`. `Failed` still does not run.
- **Services:** `services.From(ctx)` (see [services.md](services.md)). Same in `Failed`, middleware, batch callbacks. Need a user: store it in a model field, then `auth.WithUser` for code that reads the logged-in user.
- **Names:** stored as package path + type (`app/jobs.ProcessPodcast`). Before renaming/moving, add `func (ProcessPodcast) JobName() string { return "podcasts.process" }`.
- **Field evolution:** queued jobs keep old fields. New field = zero value, so pick a safe zero. Rename a field: keep the old name in a `json` tag. New model field: pointer or slice.

## Dispatching

```go
id, err := queue.Dispatch(r, jobs.ProcessPodcast{PodcastID: podcast.ID}) // queue.JobID
_, err = queue.OnConnection("reports").OnQueue("podcasts").Delay(10*time.Minute).Dispatch(r, job)
_, err = queue.DelayUntil(event.StartsAt.Add(-time.Hour)).Dispatch(r, job)
```

- Handlers pass `r`; commands, listeners, jobs pass `ctx`.
- `DelayUntil` uses the app clock (test time travel works). Past time = run now. `sync` ignores delays.
- `queue.Options{Queue: ...}` sets a default queue; `OnQueue` overrides.
- **Transactions:** dispatch with the tx `ctx`. The push waits for the outermost commit; rollback discards. Same for `Bulk`, chains, batches. Push failure after commit is reported by `db.Transaction`, not returned.
- `queue.DispatchSync(r, job)` runs now, through middleware, returns `Handle`'s error. Runs even inside a tx, so it sees uncommitted writes.
- `queue.OnQueue("x").Bulk(r, typedSlice)` pushes in few requests, returns IDs in order. Partial failure possible: earlier jobs may be queued. Need tracking/callbacks: use a batch.
- **Debounce:** `queue.Options{DebounceFor: 30*time.Second, MaxWait: 2*time.Minute}` plus `DebounceID() string` to group. Newer pending dispatch supersedes. No `DebounceID` = every dispatch of the type supersedes. State in default cache store: must be shared (`database`/`redis`). `sync` does not debounce.

## Retries and timeouts

Default: one attempt, no retry. Set `JobOptions() queue.Options`. The worker reads it from the queued job, so a deploy changes queued jobs too, and it may use the job's fields.

| Option | Meaning | Default |
|---|---|---|
| `Queue` | Default queue | connection default |
| `Tries` | Max attempts, releases included | `1` |
| `Backoff` | Wait before each retry; last repeats | none |
| `Timeout` | Max per attempt | 60s |
| `RetryFor` | Retry window after dispatch; replaces `Tries` | none |
| `MaxErrors` | Failed attempts before stopping | `Tries` |
| `DebounceFor`, `MaxWait` | Debounce | off |
| `FailWhenMissingModels` | Fail on missing model row | delete |

- Timeout ends the attempt `ctx` and fails with `*queue.TimeoutError`. Go cannot kill a goroutine: pass `ctx` to every query and request.
- Retrying attempt = warning log. Permanent failure = `failed_jobs` row, `Failed` called, error reported (see [errors.md](errors.md)).
- Jobs that release often: `RetryFor: time.Hour, MaxErrors: 3`. Error counts in default cache store: must be shared.

## Inside a job

- `queue.AttemptOf(ctx)`: `Number()` (from 1), `ID()`, `Name()`, `Connection()`, `Queue()`.
- Return `queue.Release(delay)` (counts toward `Tries`; prefer `RetryFor`), `queue.Delete()`, or `queue.Fail(err)` (no more retries). Other errors fail the attempt.
- Returning `*rate.TooManyAttemptsError` releases until the limit allows; fails if past `RetryFor` (see [rate-limiting.md](rate-limiting.md)).
- `Failed(ctx, err) error` runs on permanent failure. Gets a fresh copy decoded from the payload (models reloaded), not `Handle`'s copy. Its error is logged.

## Middleware

`queue.Middleware` = `func(ctx context.Context, next func(ctx context.Context) error) error`. May run code before/after, skip `next`, or return `Release`/`Delete`/`Fail`. Pass data with a constructor: `SkipUnverifiedUsers(userID int64) queue.Middleware`.

```go
func (j SendNewsletter) Middleware() []queue.Middleware {
	return []queue.Middleware{SkipUnverifiedUsers(j.UserID), MailRateLimit}
}
```

- Runs in listed order (first wraps the rest). Build the slice conditionally or share via a func.
- `Timeout` covers middleware plus `Handle`. Runs on `sync`, `DispatchSync` and test attempts too.
- Prevent self-overlap: build a middleware on a cache lock (see [cache.md](cache.md)).

## Chains

```go
_, err = queue.NewChain(jobs.ProcessPodcast{ID: id}, jobs.OptimizePodcast{ID: id}).
	Then(jobs.ReleasePodcast{ID: id}).
	Catch(jobs.PodcastFailed{ID: id}).
	OnQueue("podcasts").
	Dispatch(r)
```

- Next job dispatches only after the previous succeeds. Failure stops the rest.
- Each job keeps its own options and retries. Release pauses the chain; delete continues it; missing-model delete ends it.
- `OnConnection`/`OnQueue`/`Delay`/`DelayUntil` apply to all; `Delay` delays the first.
- NOTE: make each chained job idempotent. If enqueueing the next job fails, the completed job is retried.
- From a running job: `queue.AttemptOf(ctx).PrependToChain(...)` (run next) / `AppendToChain(...)`. Enqueued only if the current job succeeds or deletes itself. Outside a chain, starts one.
- **Callbacks** (`Catch`) are structs listed in `jobs.All` with `Catch(ctx, err) error`. Run inline before `Failed`, not retried, errors logged. Missing model rows skip the callback unless `FailWhenMissingModels`. Long cleanup: dispatch a job from it. Retrying the failed job later resumes the chain.

## Batches

```go
batchID, err := queue.NewBatch(jobA, jobB, jobC).
	Name("Import CSV").
	Then(jobs.ImportFinished{ImportID: id}).
	Catch(jobs.ImportFinished{ImportID: id}).
	Dispatch(r) // queue.BatchID
```

Parallel jobs, any order. Tracked in `job_batches`/`job_batch_jobs` on the default DB, whatever the driver. `OnConnection`/`OnQueue`/`Delay`/`DelayUntil` route all jobs.

| Callback method | Called when |
|---|---|
| `Then(ctx) error` | Every job succeeds |
| `Catch(ctx, err) error` | First permanent failure |
| `Finally(ctx) error` | All jobs finished (success, fail or skip) |

- Callbacks are structs in `jobs.All`. A method may take `*queue.Batch` after `ctx` (`TotalJobs`, `FailedJobs`...). In a chain's `Catch` it is nil. Register several by calling again.
- Nesting: a batch may hold chains; a chain may hold batches (advances when the batch finishes). Cancelled batch stops the outer chain.
- From a batch job: `attempt.AddToBatch(...)` (batch stays open), `attempt.CancelBatch()` (pending jobs skipped, no `Then`). Outside: `queue.CancelBatch(ctx, batchID)`.
- `queue.FindBatch(r, queue.BatchID(s))` returns `(batch, ok, err)`. `*queue.Batch` encodes JSON with `processed_jobs`, `progress`; has `TotalJobs`, `PendingJobs`, `FailedJobs`, `Progress()`, `Finished()`, `Cancelled()`.
- Default: first failure cancels the batch, runs `Catch`, skips the rest. `AllowFailures()` keeps going; `Then` runs only after failed jobs are retried and succeed. `laravel queue:retry-batch ID` works only for `AllowFailures` batches. A retry can reopen a batch and rerun `Finally`: make `Finally` idempotent.
- Prune: `laravel queue:prune-batches` (finished >24h; `--hours`, `--unfinished=N`, `--cancelled=N`). Schedule daily. Pruned unfinished batches never run callbacks.

## Running the worker

`laravel queue:work`. Workers keep the code they started with. Locally, `npm run dev` runs server, worker, scheduler and Vite, restarting on Go/`.env` changes.

| Option | Meaning | Default |
|---|---|---|
| `CONNECTION` | Connection to process | default |
| `--queue=high,default` | Queues, priority order | connection default |
| `--concurrency=4` | Jobs at once (goroutines; best for I/O) | `1` |
| `--sleep=3` | Idle poll wait, seconds | `3` |
| `--max-jobs=N`, `--max-time=S` | Exit after N jobs / S seconds | none |
| `--stop-when-empty` | Exit when queues empty | off |

- Finishes in-flight jobs before exiting. Each job claimed by one worker across processes/servers.
- Production: supervise (systemd `ExecStart=/srv/app/app queue:work --concurrency=4`, `Restart=always`, `KillSignal=SIGTERM`, `TimeoutStopSec=150`). Set stop timeout > 2x the longest job `Timeout` so `Failed` can run. See [deployment.md](deployment.md).
- Killed worker: another reclaims its jobs after ~1 min; counts as one attempt.
- Cloud managed queues autoscale workers; no supervisor.
- Deploy: `laravel queue:restart` (graceful). `queue:pause [conn:]queue` / `queue:continue`, `--all`. Restart and pause signals use the default cache store: must be shared.
- Depth: `sizes, ok, err := queue.From(ctx).Sizes(ctx, "database", "emails")` gives `Pending`, `Delayed`, `Reserved`, `Total()`. `ok` false when the driver cannot count.

## Failed jobs

`queue:failed` (newest first), `queue:retry ID|all` (fresh attempt count), `queue:forget ID`, `queue:flush [--hours=48]` (schedule it), `queue:clear database --queue=emails` (deletes pending jobs). Cloud: use the dashboard.

## Events

Listen in `listeners.All` (see [events.md](events.md)). Both have `Job queue.JobInfo` (`ID`, `Name`, `Connection`, `Queue`, `Attempt`). Listener errors are logged. `sync` and `DispatchSync` dispatch none.

- `queue.JobProcessed`: every attempt; `Duration`, `Outcome` in `queue.Succeeded`, `Released`, `Deleted`, `Debounced`, `MissingModels`, `Retrying`, `Failed`.
- `queue.JobFailed`: permanent failure, after `Failed`; `Err`.

| `Err` type | Cause |
|---|---|
| `*queue.TimeoutError` | Exceeded `Timeout` |
| `*queue.MissingModelsError` | Model row gone with `FailWhenMissingModels` |
| `*queue.PanicError` | Job panicked |
| `*rate.TooManyAttemptsError` | Rate limit outlasted `RetryFor` |
| app errors | From `Handle` or `queue.Fail` |

## Writing a driver

Implement `queue.Driver` (`Push`, `Reserve`, `Clear`) and `queue.Reserved` (`Queue`, `Payload`, `Attempts`, `Renew`, `Delete`, `Release`). The worker handles retries, timeouts and failed jobs, renewing every `queue.Heartbeat` against `queue.Lease`. Return false from `Renew`/`Delete`/`Release` when the lease was lost. Optional: `queue.BulkPusher`, `queue.Sizer`, `queue.Failer`.

- Register in `Register`: `app.QueueConnection("cloudflare", queue.Connection{Driver: ..., Queue: "..."})`, settings from `app.Env()`. Packages list jobs with `Registrar.Jobs`.
- NOTE: one driver value is shared by all dispatches and worker goroutines. Make it concurrency-safe; hold a pool or one `httpclient.New` client (see [http-client.md](http-client.md)).
- Contract test: `queuetest.TestDriver(t, driver)` against a real backend.

## Testing

Tests route every job to `sync`, even when a connection is named. Unfaked jobs run immediately.

- `queued := queuetest.New(client)`: `AssertPushed[T]()`, `AssertPushed(func(job queuetest.Job[T]) bool)` (`Job`, `ID`, `Connection`, `Queue`, `Delay`), `AssertPushedTimes[T](n)`, `AssertNotPushed[T]()`, `AssertNothingPushed()`, `Pushed[T]()`. Records after commit; round-trips the payload, so unstorable jobs fail the test. `queuetest.Only(...)` / `queuetest.Except(...)`.
- One attempt: `client.Attempt(job)` then `AssertSucceeded`, `AssertReleased`, `AssertReleasedAfter(d)`, `AssertDeleted`, `AssertFailed`, `AssertFailedWith(target)`. Runs middleware, uses test services, no retry, no `Failed`. `queuetest.Number(3)` sets the attempt number.
- Chains: `queued.AssertChained[jobs.ShipOrder](jobs.RecordShipment{}, ...)`, `job.Chain` inside `AssertPushed`, `AssertPushedWithoutChain[T]()`. After `client.Attempt`: `.AssertChained(...)`, result `Chained`.
- Batches: `queued.AssertBatched(func(batch queue.Batched) bool)` (`Name`, `Jobs`, `Then`, `Catch`, `Finally`, `AllowFailures`), `AssertBatchCount(n)`, `AssertNothingBatched()`. Call callbacks directly with `client.Context()`. `client.Attempt(job, queuetest.InBatch())`: result `AddedToBatch`, `AssertBatchCancelled()`.
- Real worker: `tests.New(t, laraveltest.Queue("database"))`, dispatch, then `client.Command("queue:work --stop-when-empty").AssertSuccessful()`.
