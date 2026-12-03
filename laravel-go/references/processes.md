# Processes

The `process` package runs external programs (`ffmpeg`, `git`, ...) and returns their output and exit code. It kills a process that overruns its timeout or outlives its request, and it fakes processes in tests. Every call takes a ctx: `r` in handlers, the received `ctx` in jobs, listeners and commands.

## Running

`process.Run(ctx, program, args...)` waits for the program to finish. No shell runs, so each argument arrives exactly as written.

```go
res, err := process.Run(r, "git", "log", "-1", "--format=%h %s")
```

| `*process.Result` | |
| --- | --- |
| `Command` | Command line, e.g. `git log -1 '--format=%h %s'` |
| `ExitCode` | Exit code, `-1` if killed |
| `Output` / `ErrorOutput` | stdout / stderr as strings (may hold binary; use `[]byte(res.Output)`) |
| `Successful()` / `Failed()` | Exit 0 / non-zero or killed |
| `EnsureSuccessful()` | `*process.ExitError` unless successful |

### Failures

A non-zero exit is not an error by itself (e.g. `grep` exits 1 when nothing matches). To treat it as one, start with `process.EnsureSuccessful().Run(...)`, or call `res.EnsureSuccessful()`. The error names the command, the exit code and the end of the output. `web.Fail` maps it to 500.

| Error | When |
| --- | --- |
| `*process.StartError` | Couldn't start. `errors.Is(err, exec.ErrNotFound)` means it isn't installed |
| `*process.ExitError` | Failed, with `EnsureSuccessful`. `Result` field holds the result |
| `*process.TimeoutError` | Ran past its timeout and was killed |
| Wraps ctx error | ctx ended first (e.g. client disconnected) and the process was killed. `errors.Is(err, context.Canceled)` |

Match with `errors.Is` / `errors.As`, e.g. `failed.Result.ExitCode == 1` maps to a 422.

### Shell commands

`process.Shell(ctx, "cat storage/logs/*.log | grep -c ERROR")` runs through `sh -c` (Unix) or `cmd /C` (Windows), for pipes, redirects and globs.

WARNING: never build a shell command from user input. `Shell(ctx, "convert "+name+" thumbnail.png")` lets a crafted file name run its own commands. Pass user input to `Run` as an argument instead, where it stays one argument.

## Options

Each option returns a new runner and leaves the original unchanged, so you can keep a template:

```go
importer := process.Dir("scripts").Timeout(2*time.Minute).Env("IMPORT_PATH", "storage/imports")
users, err := importer.Run(ctx, "bash", "import.sh", "users")
```

- `Dir(path)`: the default is the base path. A relative path resolves against it; an absolute path is allowed.
- `Timeout(d)`: the default is 60s and `Timeout(0)` removes the limit. Overrunning gives `*process.TimeoutError`.
- `IdleTimeout(d)` kills a process that writes no output for too long, e.g. a script stuck on a network call.
- The timeout error's `Result` holds the output written before the kill. Its `Idle` field is true for an idle timeout.
- Processes inherit the app env, including `.env`. `Env(k, v)` sets or replaces a variable. `UnsetEnv(k)` removes one.
- SECURITY: for programs you don't fully trust, use `WithoutInheritingEnv()` to keep secrets like `APP_KEY` away from them. It passes only the vars you set, so also set `PATH`.
- `Input(text)` writes stdin, then closes it. Without `Input`, stdin is empty and never blocks.

## Output while running

- `Stdout(w)` / `Stderr(w)` copy output to any `io.Writer` as it arrives, e.g. `c.Stdout()` in a command ([console.md](console.md)). A failed write doesn't stop the process; `Run` returns the write error at the end.
- `Quietly()` leaves output out of `Result`, but writers still get it. Use it for huge output such as a `pg_dump` piped to a file.

## Starting

- `Start(ctx, ...)` returns a `*process.Running` right away. `Wait()` returns the `*process.Result`.
- The process stops when the ctx given to `Start` ends, so a handler's process stops with the request.
- `PID()`. `Done()` returns a channel that closes on exit, for use in `select`. `StartShell` is the shell variant.
- `for chunk := range running.Chunks(ctx)` iterates stdout and stderr since start. A second loop resumes where the first stopped. A chunk may be a partial line or several lines, so split it yourself.
- `WaitUntil(ctx, func(chunk string) bool)` returns true on a match. It returns false if ctx ends or the program exits first. It reads from process start, so earlier output still matches. Keep the match text short, since it may split across chunks.
- `Stop(grace)`: on Unix it sends `SIGTERM` and kills after the grace period. On Windows it kills at once. It returns the `*process.Result`.
- `Signal(syscall.SIGUSR2)` works on Unix only.
- On Unix, signals, `Stop`, timeouts and ctx end also reach child programs, including those spawned by a shell.

## Concurrent processes

`task.Run(ctx, fns...)` runs one process per func with its own ctx. The first failure cancels the others, which kills their processes ([tasks.md](tasks.md)).

## Testing

- `processtest.New(client)` records processes instead of running them. Every process gets an empty, successful result by default.
- Each test app has its own fake. The fake also covers `client.Context()` calls, e.g. a job's `Handle`.
- NOTE: the scheduler's `Exec` and `Shell` tasks don't use `process`, so they are not faked.
- `Respond(pattern, answer)`: the pattern matches the whole command line and `*` is a wildcard. The first match wins.
- Answers:
  - `processtest.Result{Output, ErrorOutput, ExitCode}`.
  - `processtest.NewSequence(...)` answers in turn. When it runs out, the run fails with `process.ErrNotFaked` unless you set `.WhenEmpty(answer)`.
  - `processtest.AnswerFunc(func(cmd *process.Command) processtest.Answer)`.
- Faked failures act like real ones, so `EnsureSuccessful` returns `*process.ExitError`.
- Faked output reaches `Stdout`/`Stderr`, `Chunks` and `WaitUntil` one line at a time.
- `processtest.TimedOut(result)` gives `*process.TimeoutError`. `processtest.FailedToStart(exec.ErrNotFound)` gives `*process.StartError`. Put a failure before a success in a sequence to test retries.
- `PreventStrayProcesses()` makes an unmatched command fail with `process.ErrNotFaked`, naming the command.
- Asserts that take an exact command line: `AssertRan`, `AssertRanTimes(cmd, n)`, `AssertNotRan`, `AssertRanInOrder(a, b)`, `AssertNothingRan()`.
- `AssertRanWhere(func(cmd *process.Command) bool)` checks more than the command line. `Command` has `Program`, `Args`, `Script` (shell), `Dir`, `Timeout`, `IdleTimeout`, `Env` (vars you set), `Input`, and `String()`.
- The command line quotes args that contain spaces. To check args exactly, compare `Program` and `slices.Equal(cmd.Args, ...)`.
- `Ran()` lists every command in order.
