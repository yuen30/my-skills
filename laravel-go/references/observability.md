# Logging and tracing

Logs go through `log/slog`. Laravel makes its logger the default `slog` logger, so libraries that use `slog` log to the same channels. Traces export over OpenTelemetry (OTLP).

## Logging config

New `.env`: `LOG_CHANNEL=stderr`, `LOG_LEVEL=info`. No log files unless `daily` is on.

| Variable | Sets | Default |
|---|---|---|
| `LOG_LEVEL` | `debug`, `info`, `warning`, `error`, plus per-package overrides | `info` |
| `LOG_FORMAT` | `text` or `json` | `text` |
| `LOG_CHANNEL` | `stderr`, `stdout`, `daily`, comma-separated | `stderr` |
| `LOG_DAILY_LEVEL`, `LOG_STDERR_LEVEL`, `LOG_STDOUT_LEVEL` | Per-channel level | `LOG_LEVEL` |
| `LOG_DAILY_FORMAT`, `LOG_STDERR_FORMAT`, `LOG_STDOUT_FORMAT` | Per-channel format | `LOG_FORMAT` |
| `LOG_DAILY_DAYS` | Days of files kept, `0` = all | `14` |

- The level applies to framework lines too. `debug` shows every query.
- Per package: `LOG_LEVEL=info,app/orders=debug,sms=warning`. A name matches a full import path or its trailing segments.
- `daily` writes `storage/logs/laravel-2026-11-12.log`. Example: keep only warnings on disk with `LOG_CHANNEL=stderr,daily` and `LOG_DAILY_LEVEL=warning`.
- `json` lines start with `time` (UTC), `level` (lowercase), `message`, then fields, then request/command/job/task tags. `log.With` values go under `context`. With tracing on, `trace_id` and `span_id` are added. On Laravel Cloud, the `laravel-cloud-socket` channel sends these lines to the Logs page.

## Writing logs

```go
slog.InfoContext(r, "Order placed.", "order", order.ID, "total", order.Total)
slog.InfoContext(r, "Order placed.", slog.Group("customer", "id", order.UserID, "email", order.Email))
```

- Always use the `...Context` funcs (`DebugContext`, `InfoContext`, `WarnContext`, `ErrorContext`) with `r` or `ctx`. `slog.Info` drops the request context.
- Keep the message constant and put details in fields, so lines are searchable and countable.

## Request context

- Each request has an ID, logged as `request_id` and returned in `X-Request-Id`. An incoming `X-Request-Id` is preserved. Read it with `r.ID()`, or `web.RequestID(ctx)` from a ctx.
- Commands tag `command`. Long-running commands (`serve`, `schedule:work`, `queue:work`) do not tag themselves; each unit they run does: `task`, `tick`, `job` + `job_id`, `workflow` + `workflow_run` (+ `step`, `attempt`).
- `log.With(r, "tenant", t)` in a middleware adds the value to later lines, reported errors and dispatched jobs ([context.md](context.md)). The finished-request line uses the starting context, so it lacks middleware-added values. Hidden values: `log.WithHidden`.

## Errors

- The error handler logs only `5xx` failures, at `error`, with method, path, `location`, `type`, and a `stack` for panics. `4xx` and failed validation are not logged. Exclude errors with `Ignore` ([errors.md](errors.md)).
- When you handle an error and carry on, report it (`r.Report`, `laravel.Report`). Do not log it yourself.

## Framework lines

Mostly `debug`. Set `LOG_LEVEL=debug` to see them.

| Line | Level |
|---|---|
| Each request (`GET /users/7 200`, `status`, `duration_ms`) | `info` when `APP_ENV=local`, else `debug`. The health route is always `debug`. |
| `command finished`, outgoing HTTP requests, cache hit/miss/write/forget, `mail sent`, `SMS sent`, `Slack message posted`, `process finished`, `query` (`sql`, `duration_ms`) | `debug` |
| Failed job attempts and scheduled tasks | `error` |
| `a workflow step failed and will be tried again` | `warning` |

- Locally (text format), stderr/stdout request lines shorten to `GET     200  /users/7  1.5ms`. Daily files keep every field.
- Hide request lines with `LOG_LEVEL=warning`. To get them back in production without access logs: `LOG_LEVEL=info,web=debug`.

## Sending logs elsewhere

- `LogHandler` option: `func(next slog.Handler, env *config.Env) (slog.Handler, error)`. Return a handler that passes records to `next` and to the service.
- `Logger` option replaces the channels and ignores `LOG_*`: `Logger: slog.New(web.LogHandler(slog.NewJSONHandler(os.Stdout, nil)))`. `web.LogHandler` adds the request ID, command/job/task tags and `log.With` values.
- Packages add handlers with `app.LogHandler` in `Register`.

### Sentry (errors)

```shell
go get github.com/getsentry/sentry-go github.com/getsentry/sentry-go/slog
```

- Initialize Sentry in `LogHandler`, not `services.New`. The logger is built before services.
- Use `sentry.NewHTTPSyncTransport()` with a timeout, so issues are sent before a deploy stops the server.
- Return `slog.NewMultiHandler(next, web.LogHandler(sentryHandler))` with `LogLevel: []slog.Level{slog.LevelError}`.
- `SENTRY_DSN` is read from `.env`. When empty, nothing is sent. An invalid DSN stops startup.
- Issues with stacks: in the `Report` hook, call `sentry.CaptureException(err)` inside `sentry.WithScope`, tagging `web.RequestID(ctx)` and each `log.Attrs(ctx)`. Set `Errors: web.Errors{Report: reportError}`.

## Tracing

Spans are recorded automatically for requests, commands, jobs, queries and more. Set an endpoint and traces start flowing. Until then, nothing is recorded and tracing costs nothing.

```ini
OTEL_SERVICE_NAME=storefront
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
```

| Variable | Does |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Base URL; `/v1/traces` is appended |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Full traces URL |
| `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_EXPORTER_OTLP_TRACES_HEADERS` | Headers, e.g. `x-api-key=secret` |
| `OTEL_SERVICE_NAME` | Service name, default `APP_NAME` |
| `OTEL_RESOURCE_ATTRIBUTES` | Extra attributes, e.g. `deployment.environment.name=production` |
| `OTEL_SDK_DISABLED` | `true` disables export but keeps the config |

- Local: `docker run --rm -p 4318:4318 -p 16686:16686 jaegertracing/jaeger`, UI at `http://localhost:16686`.
- Spans are batched in the background. An unreachable tool only logs a warning. Pending spans are flushed before a command exits or the server shuts down.
- Sentry: set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` to the project's OTLP endpoint and `OTEL_EXPORTER_OTLP_TRACES_HEADERS="x-sentry-auth=sentry sentry_key=your-public-key"`.
- Sampling: `OTEL_TRACES_SAMPLER=parentbased_traceidratio` and `OTEL_TRACES_SAMPLER_ARG=0.1` keep 10%. Continued traces follow the upstream decision.

### What is traced

- HTTP requests (not the health route): `GET /users/{user}`.
- Commands (not long-running ones), job attempts, scheduled tasks, ticks, `background` tasks (`r.Background`/`laravel.Background`), workflow runs (`workflow orders.checkout`) and steps (`step charge card`).
- Outgoing HTTP attempts, queries (`SELECT orders`), `BEGIN`/`COMMIT`/`ROLLBACK`, cache ops (`cache.get`), Redis (`GET`, `PIPELINE`, `MULTI`), `mail.render`/`mail.send`, `sms.send`.
- Marked failed: a 5xx request, a command error, a failed job/task/tick/background/workflow, a failed query/cache/Redis/mail/SMS op, an outgoing 4xx/5xx or no response, and a cache value that will not decode.
- Each outgoing retry is its own span with its own `traceparent`. Retries record `http.request.resend_count`.
- A query span stays open until its rows are closed. Redis spans record server address, port and DB number.

### Redaction

- Spans never include bound query params, Redis args, cached values, mail addresses/subjects/bodies, SMS numbers/text, or response bodies.
- `db.query.text` replaces literals with `?`. `url.full` drops userinfo and sets query values to `REDACTED`.
- Laravel failures record `error.type` and a data-free description (e.g. `database error 22P02`, `HTTP 404`, `timeout`). JSON errors become `JSON error` with type `json`. Your own errors keep their message with type `_OTHER`.
- The full error still goes to logs and `Report`.
- SECURITY: your own log lines, URL paths, route params and cache keys are exported as written. Keep secrets out of them. Third-party `slog` lines stay in logs only.

### Context matters

Spans attach through the `context.Context` you pass. Pass `r` or the job/command `ctx` down to the work. A `context.Background()` query appears in no trace.

### Your own spans

```go
ctx, span := tracing.Start(ctx, "PopularPosts", "user.id", user.ID)
defer span.End()
```

- Child of the active span. Work run with the returned `ctx` nests under it.
- Attributes: slog-style pairs, `slog.Attr`, or `attribute.KeyValue`. Only what you pass is recorded.
- `tracing.Span` is OpenTelemetry's `trace.Span`: `span.SetAttributes(...)`, `span.SetStatus(codes.Error, err.Error())`.
- Logs written with the span's ctx, at or above the log level, become span events. `task` work and background work stay inside the span.
- Long-running commands have no span. There `tracing.Start` begins a new trace, e.g. one per refresh pass.

### Across services

- W3C Trace Context: an incoming `traceparent` continues the trace, and outgoing HTTP requests send one.
- Jobs continue the dispatcher's trace, even on another server. Chained jobs continue the previous job's trace.
- `schedule:run` links scheduled commands beneath the task. Under `schedule:work`, each task starts its own trace.
- External programs join via the `TRACEPARENT` and `TRACESTATE` env vars.

### Another exporter

```shell
go get go.opentelemetry.io/otel/sdk go.opentelemetry.io/otel/exporters/stdout/stdouttrace
```

- Set `options.TracerProvider = sdktrace.NewTracerProvider(sdktrace.WithBatcher(exporter))` in `main.go` before `laravel.Run(options)`. It replaces the `OTEL_*` exporter and is shut down on exit.
- Put it in `main.go`, not `bootstrap/app.go`, so tests do not print spans.
- `main` runs before `.env` is read, so the SDK reads `OTEL_SERVICE_NAME` and `OTEL_TRACES_SAMPLER` only from the process env. Name the service in code with `sdktrace.WithResource`.
