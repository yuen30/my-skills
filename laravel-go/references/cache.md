# Cache

One API for every store. Functions take a `context.Context` first: pass `r` in handlers, the received `ctx` in jobs, listeners and commands. For work that outlives the request, use `r.Background` (see [context.md](context.md)), never a bare `go`.

```go
users, err := cache.Remember(r, "users:count", 10*time.Minute, func(ctx context.Context) (int, error) {
	return db.Table("users").Count(ctx)
})
```

## Stores

`CACHE_STORE` picks the default store.

| Store | Keeps values |
|---|---|
| `memory` | In each process's memory. Default when `CACHE_STORE` is unset. |
| `database` | Shared DB table. New apps use this, so values, locks and rate limits are shared. |
| `redis` | Shared Redis/Valkey server. |
| `failover` | First store in a list that works. |
| `discard` | Nowhere. Every read misses. |

`CACHE_PREFIX` goes in front of every key. Default comes from the app name (like `laravel_cache_`).

### Database store

- Tables `cache` and `cache_locks`, created by `cache.CreateTables(ctx)` in the `create_cache_table` migration. Run `laravel migrate` first.
- Rename with `DB_CACHE_TABLE` and `DB_CACHE_LOCK_TABLE`.
- Other DB: add it to `cfg.Database.Connections` (see [configuration.md](configuration.md)), name it in `DB_CACHE_CONNECTION`. Locks elsewhere: `DB_CACHE_LOCK_CONNECTION`.
- Expired rows are deleted about once an hour. No scheduled task needed. Prune now: `laravel cache:prune [store]`.

> NOTE: cache writes on the store's DB join your transaction and roll back with it. Use `DB_CACHE_CONNECTION` to keep them independent. Locks do not join transactions, except on SQLite.

### Redis store

- Values on the `cache` Redis connection (DB 1 unless `REDIS_CACHE_DB`). Locks on the `default` connection.
- Override with `REDIS_CACHE_CONNECTION` and `REDIS_CACHE_LOCK_CONNECTION`. Redis expires keys itself, so no pruning.

> WARNING: flushing the `redis` store deletes every key in the `cache` connection's Redis DB, whatever the prefix. Keep your own Redis keys in another DB.

### Failover store

`CACHE_STORE=failover` with `CACHE_FAILOVER_STORES` (default `database,memory`). Moves to the next store when an operation fails and logs a warning. Values are not copied between stores. Locks never fail over: they always use the first store.

### Several stores

`cache.Named(r, "database")` returns a `*cache.Cache` with a method for each function below (`reports.Remember[int](...)`). An unknown store, or `database` without a DB, panics.

## Reading

```go
name, ok, err := cache.Get[string](r, "user:42:name") // type in brackets is required
cached, err := cache.Has(r, "user:42:name")
code, ok, err := cache.Pull[string](r, "invitation:42:code") // read and remove
names, err := cache.Many[string](r, "user:1:name", "user:2:name") // missing keys absent from map
```

### Remember and Flexible

- `cache.Remember(ctx, key, ttl, fn)` returns the cached value, or calls `fn` and stores its result. An error from `fn` is returned and nothing is cached.
- No stampede protection: concurrent misses all call `fn`. Use an [atomic lock](#atomic-locks) when the work must run once.
- `cache.Flexible(ctx, key, fresh, total, fn)`: fresh window returns the value. Between fresh and total, it returns the stale value and refreshes in a new goroutine. After total, it recomputes like `Remember`.
- Flexible's background call gets a ctx the request end does not cancel. Use that `ctx` in `fn`, not `r`. A failed refresh is logged, and the stale value keeps being served.

## Writing

- `cache.Put(ctx, key, value, ttl)`. Every value needs a TTL. Values are stored as JSON.
- Decode mismatch: `Get` returns an error. `Remember` and `Flexible` treat it as missing and recompute, so a struct change after deploy keeps working.
- `cache.Add` stores only if the key is missing, in one step. Returns `true` if this call stored it.
- `cache.PutMany(ctx, map[string]any{...}, ttl)`. `cache.Touch(ctx, key, ttl)` gives a new TTL, reports whether the key existed.
- Counters: `cache.IncrementOrAdd(ctx, key, by, ttl)` creates or increments. `cache.Increment(ctx, key, by)` keeps the TTL, reports `false` if missing. Negative `by` decrements.

## Removing

- `cache.Forget(ctx, key)`, `cache.Flush(ctx)`, or `laravel cache:clear [store]`.
- `cache:clear` cannot clear a running server's `memory` store. Restart the server.

> WARNING: flushing ignores `CACHE_PREFIX`. Flushing a `database` store empties the whole table, including other apps' values.

## Memoizing reads

`cache.Memo(r)` returns the default store with a per-request memo. Repeat reads of a key come from memory. Every `cache.Memo(r)` in one request shares the memo. Writing or forgetting a key clears its memo entry. Other store: `cache.Named(r, "database").Memo()`.

## Atomic locks

Locks on `database` and `redis` are shared across processes and servers. `memory` locks coordinate one process only. `discard` does not enforce locks.

```go
lock := cache.Lock(r, "reports", 10*time.Second)
acquired, err := lock.Run(r, func(ctx context.Context) error { return nil }) // releases on return or panic
err = lock.BlockRun(r, 5*time.Second, func(ctx context.Context) error { return nil })
```

- `BlockRun` waits up to the given time. On timeout it returns `*cache.LockTimeoutError`, which `web.Fail` renders as `423 Locked`. Check it with `errors.AsType[*cache.LockTimeoutError](err)`.
- Manual: `Acquire` or `Block`, paired with `defer lock.Release(r)`.
- With a DB transaction, take the lock before starting the transaction, so release happens after commit.

> WARNING: release every lock you take with `Acquire` or `Block`, or prefer `Run`/`BlockRun`. An unreleased lock stays held until its TTL ends.

### Across processes

- `lock.Owner()` returns the holder token. Pass it to a job.
- In the job: `cache.RestoreLock(ctx, "processing", j.Owner).Release(ctx)`.
- Release regardless of owner: `cache.RestoreLock(r, "processing", "").ForceRelease(r)`.

### Refreshing

- Take a short lock and call `lock.Refresh(ctx)` before each step. It extends by the original TTL, and reports `false` if another owner holds it. An expired, untaken lock is taken again.
- A restored lock does not know its TTL. Use `RefreshFor(ctx, 2*time.Minute)`.

## Logging

`debug` lines per key, with store name and unprefixed key, never the value. See [observability.md](observability.md).

| Message | When |
|---|---|
| `cache hit` | A read finds a value. |
| `cache missed` | A read finds no value. |
| `cache written` | A value is stored or a counter changes. |
| `cache forgotten` | A key is removed. |
| `cache flushed` | A store is flushed. |

## Stores of your own

Implement `cache.Store`: `Get`, `Put`, `CompareAndSwap`, `Increment`, `Forget`, `Flush`, `AcquireLock`, `ReleaseLock`, `LockOwner`. It keeps bytes by key. Laravel handles JSON, prefixes, TTLs and logging.

- `CompareAndSwap` must check and write in one step. `Add` and rate limiting depend on it.
- Optional: `cache.ManyStore` (`GetMany`, `PutMany`), `cache.PruningStore` (`Prune`, used by `cache:prune`).
- Register in `Register` with `app.CacheStore("memcached", store)`, then `CACHE_STORE=memcached`. Works in `cache.Named` and `CACHE_FAILOVER_STORES`. A built-in name like `redis` replaces the built-in store.

## Testing

Tests use the `memory` store, empty per test. Pass `client.Context()` to `cache` functions. Test expiry with `client.Travel(2 * time.Hour)` instead of waiting.
