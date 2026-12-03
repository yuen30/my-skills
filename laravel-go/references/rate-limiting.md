# Rate Limiting

Cap how often an action happens in a window. Over the limit: `429 Too Many Requests`. Uses brute-force protection, API fairness, third-party quotas in jobs.

**Store:** counts live in the default cache store (see [cache.md](cache.md)). `memory` is per process and resets on restart: dev and tests only. Production: `database` or `redis`, shared by all servers. `discard` keeps no counts, so nothing is throttled.

## Throttling routes

```go
route.Post("/messages", messages.Store).Middleware(middleware.ThrottlePerMinute(60))
```

- Also `ThrottlePerSecond`, `ThrottlePerHour`, `ThrottlePerDay`, `ThrottlePer(100, 5*time.Minute)`. Each returns a chainable `middleware.Throttle`.
- Token bucket: a client may burst its allowance, then regains attempts steadily (60/min = about one per second).
- Ordinary middleware (see [middleware.md](middleware.md)): whole API with `m.API.Append(middleware.ThrottlePerMinute(60))`.
- Routes with the same limit share each client's count. Separate count: `.WithBucket("uploads")`.
- Nested groups with throttles: every throttle counts. Exclude one route: `.Without(middleware.Throttle{})`.

### Who is counted

- Logged-in user: by user ID, across devices and IPs. Guest: by IP from trusted proxies.
- Request guards log in inside `auth.Via`. Put the throttle **after** it, or the user falls back to IP:
  `route.Middleware(auth.Via(apitokens.User), middleware.ThrottlePerMinute(60))`.

### More limits

- `ThrottlePerMinute(10).WithLimits(rate.PerDay(100))`: must pass every limit.
- `ThrottlePerMinute(1000).WithBucket("signups").Globally()`: one count for all clients. Name the bucket so global throttles do not collide.
- Per-request limit: write a middleware that builds a `Throttle` and calls `.Handle(r, next)`. `WithKey(fmt.Sprintf("team:%d", team.ID))` picks whose requests count (in place of user/IP).
- `WithBucket` = what is counted; `WithKey` = whose; `Globally` = everyone. Combine bucket + key for per-feature counts. A bucket keeps usage when the limit changes.

### Responses

- Every throttled response: `X-RateLimit-Limit`, `X-RateLimit-Remaining`.
- Over limit: handler never runs. `429` with `Retry-After` (seconds).
- It is a `*rate.TooManyAttemptsError`: JSON or error page (see [errors.md](errors.md)). Custom page: in `Errors.Render`, `errors.AsType[*rate.TooManyAttemptsError](err)`, read `RetryAfter`, return your response; rate headers are still added.

## Limiting your own code

Functions in `rate` take ctx (`r` in handlers), then a key like `messages:<userID>`.

```go
if _, err := rate.Attempt(r, fmt.Sprintf("messages:%d", user.ID), rate.PerMinute(5), rate.PerDay(100)); err != nil {
	return web.Fail(err) // same 429 as Throttle
}
```

- `rate.Attempt` counts the attempt; returns `rate.Quota` or `*rate.TooManyAttemptsError`.
- Several limits: all must pass. A key keeps one count per span, so give each limit a different span.

### Counting only failures (login)

- `rate.Check` checks capacity without counting. `rate.Hit` counts a failure. `rate.Clear` resets on success.
- SECURITY: key on email + IP, e.g. `"login:" + strings.ToLower(form.Email) + "|" + r.IP()`. Allow 5 failures per minute.
- Flow: `Check`; on `*rate.TooManyAttemptsError` return `web.Fail(tooMany.On("email", "Too many login attempts. Please try again in :seconds seconds."))`.
- Then `auth.Attempt`; on `*web.InputError` call `rate.Hit`; on success call `rate.Clear`.
- `On` turns the error into a field validation error, so the form keeps the user's input. `:seconds` is the wait, rounded up.

### Jobs

- Returning `*rate.TooManyAttemptsError` from `Handle` releases the job until the limit allows (see [queues.md](queues.md)). The limit is shared across workers.
- Use `RetryFor`, not fixed `Tries`. Past `RetryFor`, the job fails at once. Cap real errors with `MaxErrors`.
- Custom behavior: check with `errors.AsType`, return `nil` to drop the work.

## Testing

- Each test gets an empty `memory` cache. No leaks between tests.
- Recovery: `client.Travel(2 * time.Minute)`, not sleep. Assert `AssertTooManyRequests()`, `AssertHeader("X-RateLimit-Remaining", "0")`.
- Default request IP `192.0.2.1`. Other guests: `client.WithIP("203.0.113.7")`. Per user: `client.ActingAs(&user)`.
