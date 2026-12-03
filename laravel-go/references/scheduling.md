# Task Scheduling

Define the schedule in code. The server needs one cron entry that runs the scheduler every minute.

## Define

`commands/schedule.go` holds `Schedule`. `bootstrap/app.go` passes it as `Options.Schedule`.

```go
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Call("prune-recent-users", PruneRecentUsers).Daily()
}
```

- `Call(name, fn)`: the name shows in `schedule:list`, in logs and in lock keys. An error or panic fails the task.
- Each run gets its own `ctx` that carries the app: DB, queue, `services.From(ctx)`, `config.From(ctx)`. See [services.md](services.md).
- `Schedule` also gets a ctx, so the schedule can depend on settings: `if billing.SyncEnabled { s.Call(...).DailyAt(billing.SyncAt) }`.

## Commands, programs, jobs

| Method | Runs |
|---|---|
| `s.Command("emails:send Taylor --force")` | Your command in a new process of the app. The line splits like a shell would, but no shell runs, so `$HOME` and `*` arrive as written. |
| `s.Command("backup:run --disk", value)` | Extra args after the line pass verbatim. No escaping needed. |
| `s.Exec("node", "scripts/report.js")` | Another program plus its args. |
| `s.Shell("node a.js \| gzip > out.gz")` | A line through a shell, for pipes and redirects. |
| `s.Job(jobs.SendWeeklyDigest{})` | Pushes a queued job when due. `.OnQueue("emails")`, `.OnConnection("redis")`. |

> SECURITY: pass `Shell` only lines you wrote. Never pass user input.

- Every process runs in the app's base directory.
- A `Call` runs inside the `schedule:run` process. A deploy or crash can stop it partway. For work over a few seconds, use `Job` and let a worker run it.
- List the scheduled job type in `jobs.All`. See [queues.md](queues.md).

## Run the scheduler

```cron
* * * * * cd /path/to/your-app && ./app schedule:run >> /dev/null 2>&1
```

- Due tasks start together. `schedule:run` waits for all of them.
- A failed task is logged. The others still run, and the exit code is 1.
- Missed minutes (server down) are not caught up.
- Laravel Cloud runs the scheduler for you. No cron entry.
- Local: `laravel schedule:work` runs due tasks each minute and shows output.
- `laravel schedule:list` shows each task and its next run in UTC. `-v` adds the full command line. `--json` gives machine output.

## Frequencies (UTC)

Without a frequency, a task runs every minute. Cron, weekdays and windows are all evaluated in UTC.

| Method | Schedule |
|---|---|
| `Cron("*/5 8-17 * * MON-FRI")` | Custom 5-field cron |
| `EverySecond()`, `EveryFiveSeconds()`, `EveryThirtySeconds()`, ... | Sub-minute |
| `EveryMinute()`, `EveryTwoMinutes()`, `EveryFiveMinutes()`, `EveryFifteenMinutes()`, ... | Minutes |
| `Hourly()`, `HourlyAt(17)`, `EveryTwoHours()`, `EverySixHours()`, ... | Hours (from midnight) |
| `Daily()`, `DailyAt("13:00")`, `TwiceDaily(1, 13)`, `TwiceDailyAt(1, 13, 15)` | Days |
| `Weekly()`, `WeeklyOn(time.Monday, "08:00")` | Weeks (default Sunday midnight) |
| `Monthly()`, `MonthlyOn(4, "15:00")`, `DaysOfMonth(1, 10, 20)`, `TwiceMonthly(1, 16, "13:00")`, `LastDayOfMonth("15:00")` | Months |
| `Quarterly()`, `QuarterlyOn(4, "14:00")`, `Yearly()`, `YearlyOn(time.June, 1, "17:00")` | Quarters, years |

## Constraints

- Days: `Weekdays`, `Weekends`, `Mondays` through `Sundays`, `Days(time.Sunday, time.Wednesday)`. Time of day: `At("13:00")`.
- `Between("08:00", "17:00")` / `UnlessBetween(...)`: inclusive ends. A window may cross midnight.
- `Environments("staging", "production")`: matches `APP_ENV`.
- `When(fn)` runs only when every `When` returns `true`. `Skip(fn)` skips on `true`. Signature: `func(ctx) (bool, error)`. An error fails the task.
- Local timezone across DST: schedule both UTC hours, then check the local hour.

```go
s.Command("reports:send").TwiceDaily(13, 14).When(func(ctx context.Context) (bool, error) {
	return date.Now(ctx).In(chicago).Hour() == 8, nil
})
```

## Overlap and several servers

- By default a task starts even while its previous run is still going.
- `WithoutOverlapping()` holds a cache lock during the run. Each `schedule:run` is its own process, so the store must be shared: `database` (with its lock table) or `redis`. The `memory` store does not work here, and `schedule:list` warns about it. See [cache.md](cache.md).
- `s.UseCache(cache.Named(ctx, "database"))` puts every task's locks in another store.
- The lock expires after 24h. `WithoutOverlappingFor(10*time.Minute)` sets a shorter time. Make it longer than the longest run.
- `laravel schedule:clear-cache` releases every overlap lock, including locks of tasks still running. Use it only after a crash.
- With the scheduler on several servers, every server runs every task. `OnOneRunner()` lets one server take that minute's lock. It needs a shared store.
- `OnOneRunner` does not stop overlap with the next minute. Add `WithoutOverlapping` when a run can exceed a minute.
- Servers identify a task by name, schedule and command. A job task is named after its type. When one job type is scheduled several times, call `Name("pro-digest")` on each, or only one runs.

## Order

Due tasks start in definition order but run at the same time. `Blocking()` on a task makes the tasks defined after it wait for it. It does not wait for earlier tasks. Steps that must always run together belong in one function or command.

## Sub-minute tasks

- `s.Command("orders:sync").EveryTenSeconds()`: `schedule:run` stays alive for the rest of the minute and repeats the task.
- Other frequency methods still choose the minutes (`EveryTenSeconds().Weekdays()`).
- A repeat that comes due while the previous run is still going is skipped. Keep these tasks short. Queue longer work, and add `OnOneRunner` when several servers run the scheduler.
- For per-process repeats inside `serve`, use a tick instead. See [tasks.md](tasks.md).
- Add `./app schedule:interrupt` to the deploy after the new binary is in place. Every running `schedule:run` stops repeating within a second and exits after its running tasks finish. The signal goes through the shared cache store, not `memory`. See [deployment.md](deployment.md).

## Output and hooks

- The scheduler discards command, program and shell output by default.
- `SendOutputTo("storage/logs/emails.log")` replaces the file. `AppendOutputTo(...)` appends. Relative paths start at the base dir, and the directory must exist.
- A `Call` or `Job` has no output. Log from it instead.
- `Before(func(ctx) error)`: if it fails, the task does not run.
- `After`, `OnSuccess`, `OnFailure` take `func(ctx, schedule.Result) error`.
- A task fails when it returns an error, panics, or exits with a non-zero status.
- `schedule.Result` fields: `Err`, `ExitCode`, `Duration`, `Output` (the output file path, joined to the base dir). In `After`, call `result.Succeeded()`.

## Events and logs

| Event (`schedule` pkg) | When |
|---|---|
| `TaskStarting` | A task starts |
| `TaskFinished` | A task and its hooks finish, success or not |
| `TaskSkipped` | `When`/`Skip`, another runner, or an overlap lock |
| `TaskFailed` | A task, check, lock or hook fails |

- Register a listener with `laravel.Listen(ReportFailedTask)` on `schedule.TaskFailed`. It reads `e.Result.Task.Name` and `e.Result.Err`. See [events.md](events.md).
- Logs written with the task's ctx get a `task=<name>` field. See [observability.md](observability.md).

## Packages

A package calls `app.Schedule(func(ctx, s) { ... })` in `Register`. Package tasks are defined before the app's tasks. See [packages.md](packages.md).

## Testing

- Do not run the scheduler in tests. Test each task's work directly.
- Inline `Call` functions cannot be tested. Give the function a name (`PruneRecentUsers`), schedule it by that name, and call it with `client.Context()`.
- Commands: `client.Command("emails:send Taylor --force").AssertSuccessful()`. See [console.md](console.md).
- Jobs: `client.Attempt(jobs.SendWeeklyDigest{}).AssertSucceeded()`.
- Date-dependent work: call `client.Travel` before the task. Use `schedule:list` to check run times.
