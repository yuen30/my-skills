# Console

Commands run from the app's own binary. No args serves the app. A command name runs that command.

```shell
laravel serve              # serve
laravel route:list         # run a command
laravel list               # every command
laravel help route:list    # a command's help
./app migrate --force      # production: the built binary, same args
```

The `ctx` a command gets carries the app, so `config.From(ctx)`, queries, `services.From(ctx)` and logging work like in handlers. There is no session or cookies.

## Writing commands

`laravel make:command posts:prune` writes `commands/prune_posts.go` and appends it to `All` in `commands/commands.go`.

```go
type PrunePosts struct{ days int }

func (*PrunePosts) Name() string        { return "posts:prune" }
func (*PrunePosts) Description() string { return "Delete stale drafts" }
func (p *PrunePosts) Flags(flags *flag.FlagSet) {
	flags.IntVar(&p.days, "days", 30, "Delete drafts older than this many `days`")
}
func (p *PrunePosts) Run(ctx context.Context, c *console.Console) error { /* ... */ return nil }
```

- `Flags` declares options on a standard `flag.FlagSet`. Options are parsed before `Run` and listed in `--help`. Each run starts from the defaults. Leave `Flags` out if there are no options.
- Positional values: `Arguments() []laravel.Argument` with `{Name, Description, Required, Many}`, read from `c.Args`. A missing required argument exits with status 2. Without `Arguments`, any argument is rejected.
- Reserved flags: `-q`, `-v`/`-vv`/`-vvv`, `-n`, `-h`. You cannot declare them.

### Exit status

| Status | When |
|---|---|
| 0 | `Run` returns `nil`. |
| 1 | `Run` returns an error or panics. Laravel prints it and reports it, so do not report it yourself. See [errors.md](errors.md). |
| 2 | Command-line mistake, such as an unknown option. Usage is shown. |
| 130 | Ctrl+C, or a returned error that wraps ctx's error. Nothing reported. |
| n | `return console.Exit(n)`: no printing, no report. |

## Registering

- `Commands: commands.All` in `bootstrap/app.go`. Add hand-written commands to `All` yourself. See [structure.md](structure.md).
- `Aliases() []string` adds shorter names. `list` groups by the prefix before the colon.
- Your command replaces a package command with the same name. A duplicate name or alias of a Laravel command, or of your own, refuses startup.
- Recurring runs: use the scheduler.

## Output

Messages go to stderr. Results (`Line`, `Table`) go to stdout, so pipes get only results.

| Method | Use |
|---|---|
| `Info`, `Step`, `Success`, `Warn`, `Error` | Messages with a colored marker. |
| `Line`, `NewLine` | Plain line, empty line. |
| `Table(headers, rows)` | Wraps cells to terminal width. Color a cell with `c.Paint(tone, text)`. |
| `Note(title, text)` | Titled message block. |
| `Markup(...)` | Inline styles: `<fg=...;bg=...;options=bold>text</>`. |
| `c.Stdout()` | `io.Writer` for libraries like `encoding/csv`. |

- Each method has an `f` variant (`Successf`, `Linef`).
- Paint tones: `console.Success`, `console.Warning`, `console.Error`, `console.Info`, `console.Accent`, `console.Muted`.
- Colors: ANSI names, Tailwind colors (`emerald-400`) or hex. Non-terminal output drops styles.

> SECURITY: wrap text you did not write (user answers, DB values) in `console.Escape` before `Markup`, so a `<` is not read as a tag.

### Verbosity

| Option | Shows |
|---|---|
| `-q`, `--quiet` | `c.Error` and failures only. |
| none | Standard messages, results, progress. |
| `-v` | Adds `Verbose` lines. |
| `-vv` | Adds `VeryVerbose` lines. |
| `-vvv` | Adds `Debug` lines. |

Before expensive detail, check `if c.Verbosity >= console.Verbose { ... }`.

## Prompts

- `c.Ask(ctx, q, opts...)` and `c.Secret` return `string`. `c.Confirm(ctx, q, def)` returns `bool`.
- Options: `console.Default("x")`, `console.Required()`, `console.Validate(func(string) error)` (asks again until valid), `console.Placeholder`, `console.Hint`.
- Menus: `c.Choice` (one) and `c.MultiChoice` (several, in list order) with `console.Default`, `console.Defaults`, `console.Searchable()`, `console.Required()`.
- Labels differ from values: `c.Select` and `c.MultiSelect` with `[]console.Item[T]{{Value, Label, Hint}}`. Defaults and validators take values.
- `console.Suggest("Go", ...)` or `console.SuggestFunc(fn)`. Tab accepts. Suggestions do not restrict input. `fn` runs per keystroke, so preload data first.
- `console.Multiline()`: Enter adds a line, Escape shows the answer, Enter submits.
- Ctrl+C during a prompt returns ctx's error. Returning it exits 130 without a report.

### Unattended

`--no-interaction` (`-n`), or stdin that is not a terminal, makes each prompt take its default. A prompt without a default fails and names the question. Give unattended commands defaults or a skip option (like `migrate --force`). `--quiet` does not disable prompts, so use `--quiet --no-interaction`.

## Progress

- `bar := c.Progress(total, msg)` with `bar.Advance(1)`. `c.Spinner(msg)` when the total is unknown.
- `Message` changes the label. `Hint` adds dim text.
- End each one with `Finish`, `Cancel` or `Fail`. These only change the display, so return an error to fail the command. `Advance` is safe from several goroutines.
- Ask questions before starting one. Show one at a time. Messages print above it. Non-terminal output shows only the final message.
- `c.ProgressEach(msg, items, fn)` stops and fails on the first error.
- `c.Spin(msg, fn)` returns `fn`'s result.
- `c.ProgressGroup` shows several bars or spinners under one heading. End it with `Finish`.

## Signals

- Default: Ctrl+C or `SIGTERM` ends `Run`'s ctx. A returned error wrapping it exits 130. A second Ctrl+C kills the process.
- Trap: `Signals() []os.Signal { return console.ShutdownSignals() }`. Signals then arrive on `c.Signals` instead of ending ctx. Check at a safe checkpoint, then `return console.Exit(130)`.
- Trapping does not stop the command, and a second Ctrl+C does not kill it. A prompt still stops on the signal.
- Unix extras: `syscall.SIGTERM`, `SIGHUP`, `SIGQUIT`, `SIGUSR1`, `SIGUSR2`. `os.Interrupt` works everywhere.

### Long-running commands

- Loop with `select` on `ctx.Done()`.
- `LongRunning() bool { return true }` runs without a whole-lifetime trace span. See [observability.md](observability.md).
- Prefer the scheduler for timetable work.
- `WithTicks() bool { return true }` enables app ticks. `laravel.CurrentHost(ctx)` then reports the command. See [tasks.md](tasks.md).

## Background work

`laravel.Background(ctx, fn)` from a command or scheduled task. When `Run` returns, Laravel waits up to `SERVER_SHUTDOWN_TIMEOUT` (default 20s), then cancels. Errors and panics are logged without changing the exit status. See [context.md](context.md).

## Testing

```go
client.Command("posts:prune --days=30").
	AssertSuccessful().
	AssertErrorOutputContains("Deleted 2 drafts.")
```

- Runs in-process with the test DB. `Command` splits on spaces, and quotes group words. Exact args: `client.CommandArgs([]string{...})`.
- stdout: `AssertOutputContains`, `AssertOutputMissing`. stderr (messages and `Run`'s error): `AssertErrorOutputContains`, `AssertErrorOutputMissing`. Also `AssertNoOutput`, `AssertExitCode`, `AssertFailed`, `AssertSuccessful`.
- Prompts: `laraveltest.Answer("question", "answer")` in ask order. `MultiChoice` takes comma-separated values, `Select` takes labels, multiline takes `\n`. A mismatched or unused answer fails the test. Without answers, prompts take defaults.
- Signals: `laraveltest.Signal(os.Interrupt)`.

> WARNING: commands do real work in tests. `key:generate` without `--show` writes `.env`. `serve` never returns, so test routes with HTTP tests.
