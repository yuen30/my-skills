# Lottery

Runs code on a fraction of calls, for example diagnostics on 1 request in 100. Laravel itself uses one to prune expired sessions.

```go
show := lottery.Odds(1, 20).Draw(r) // true on a win
```

- `Draw` takes a ctx so tests can decide the result. Draw anywhere: handlers, middleware.
- Every `Draw` is a new draw, so the same user gets different results on different visits.
- To give each user one result that sticks (a 1-in-10 rollout), draw inside a feature flag. The flag stores the result per user (see [features.md](features.md)).

## Session cleanup odds

The default is 2 in 100. Change it in `configure` (see [configuration.md](configuration.md), [state.md](state.md)):

```go
cfg.Session.Lottery = lottery.Odds(1, 50)
```

## Testing

Pass `laraveltest.Lottery` to the test client. It decides every draw in that test's app, including session cleanup and feature-flag draws:

```go
client := tests.New(t, laraveltest.Lottery(lottery.AlwaysWin))

laraveltest.Lottery(lottery.AlwaysLose)
laraveltest.Lottery(lottery.Fix(true, false)) // next draw wins, then loses, then random again
```

- Each test builds its own app, so `AlwaysWin` in one test never affects parallel tests.
- `Fix` hands out results in the order draws happen across the whole app. In an HTTP test, session middleware and a `share` func may draw before your handler. To control a handler's draw, use `AlwaysWin`/`AlwaysLose`, or pin a flag with `feature.Fake`.

See [testing.md](testing.md).
