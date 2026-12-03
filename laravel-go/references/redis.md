# Redis

Named Redis connections, configured like DB connections. Each one gives you a [go-redis](https://redis.uptrace.dev) client. Valkey works too, including managed Valkey on Laravel Cloud. The same connections back the [cache](cache.md), [sessions](state.md) and [queues](queues.md).

## Connections

They live in `cfg.Redis.Connections`. New apps get two, and both read the same env vars:

| Connection | URL | Default DB |
|---|---|---|
| `default` | `REDIS_URL`, or `redis://127.0.0.1:6379` | `REDIS_DB`, or 0 |
| `cache` | `REDIS_URL`, or `redis://127.0.0.1:6379` | `REDIS_CACHE_DB`, or 1 |

- The cache gets its own DB, so a cache flush does not erase app data.
- A DB number in the URL (`redis://redis.internal:6379/2`) applies to both connections. Leave it out unless you want them to share one DB.
- Schemes: `redis://` (TCP), `rediss://` (TLS), `unix:///run/redis.sock`.
- Percent-encode `@ : / #` in a password: `p@ss` becomes `p%40ss`.
- Connect and response timeouts are 5s each. Override them in the URL query, like `?read_timeout=10s`. The query also takes the client's other options, like `pool_size=20`.

Add another connection in `configure` (see [configuration.md](configuration.md)):

```go
cfg.Redis.Connections["reports"] = config.RedisConnection{
	URL: env.String("REDIS_REPORTS_URL", "redis://reports.internal:6379"),
	DB:  2,
}
```

> WARNING: Queue keys (`queues:{default}`) and the keys you store yourself have no app prefix. If production and staging share a Redis server, give each one its own DBs with `REDIS_DB` and `REDIS_CACHE_DB`. Otherwise one environment's workers run the other's jobs.

### Clusters

To use a cluster, list seed nodes in `Cluster` instead of `URL`. The client finds the other nodes.

```go
cfg.Redis.Connections["sessions"] = config.RedisConnection{
	Cluster: []string{"redis://10.0.0.1:6379", "redis://10.0.0.2:6379"},
}
```

- The first node's credentials and query apply to every node.
- Only DB 0 works. Setting `DB` on a cluster connection fails.
- Multi-key commands and transactions need every key in the same hash slot. Group keys with a hash tag: `{user:42}:name`, `{user:42}:email`.

## Commands

`redis.Default(ctx)` returns the default connection's client. Pass `r` in handlers, and the received `ctx` in commands and jobs. Every command method also takes the ctx and returns a command. Call `.Result()` on it to wait for the reply.

```go
views, err := redis.Default(r).Incr(r, fmt.Sprintf("post:%d:views", id)).Result()
```

- Reply types: `Get` returns `string`, `LRange` `[]string`, `Incr` `int64`, `HGetAll` `map[string]string`.
- A missing list or hash returns an empty collection. Only `Get` on a missing key returns `redis.Nil`, so check for it with `errors.Is(err, redis.Nil)`.
- TTL: `Set(r, key, data, 10*time.Minute)`, or `Expire`. A TTL of `0` keeps the key until you delete it.
- Values are strings. Encode structs yourself (`json.Marshal`, then `Set`; `Get(...).Bytes()`, then `json.Unmarshal`), or use the [cache](cache.md), which encodes for you.
- Other reply types: call `Bytes`, `Int` or `Bool` instead of `Result`.
- For a command without a method, use `Do(r, "CLIENT", "INFO")` and read the reply with `Text`, `Int64`, `Slice`, etc.

### Choosing a connection

`redis.Connection(ctx, "reports")` returns the client for another connection.

- Every call with the same name returns the same client, which has one pool shared by all requests. Look the client up where you need it. Don't store it on structs and don't close it.
- An unknown name panics.
- Laravel connects on the first command, so connection errors only show up when a command runs.

## Pipelines and transactions

- `Pipelined(ctx, func(pipe redis.Pipeliner) error {...})` sends many commands in one round trip. They run in order, but other clients' commands may run between them.
- `TxPipelined` wraps the commands in `MULTI`/`EXEC`, so they run atomically. Keep the returned `*redis.IntCmd` (etc.) and read `.Val()` after the call returns.
- Inside a transaction, a command cannot see an earlier command's result. Use a Lua script when you need to branch on intermediate values.

```go
var countVisit = redis.NewScript(`
local counter = redis.call("incr", KEYS[1])
if counter > 5 then redis.call("incr", KEYS[2]) end
return counter
`)

counter, err := countVisit.Run(r, redis.Default(r), []string{"first-counter", "second-counter"}).Int64()
```

`Run` takes the client, the key names (`KEYS` in Lua) and any extra args (`ARGV` in Lua).

## Pub/Sub

- `Publish(r, "orders", message)` sends a string or bytes, so JSON-encode structs first.
- `Subscribe(ctx, "orders", "refunds")` opens a dedicated connection and delivers messages through `subscription.Channel()`. `PSubscribe(ctx, "users.*")` subscribes by glob pattern. Closing the subscription unsubscribes and closes its connection.
- A subscriber listens until stopped, so run it in a [console command](console.md). Loop on `select` over `ctx.Done()` and the message channel, and `defer subscription.Close()`.

| Field | Holds |
|---|---|
| `Channel` | The channel the message was published on |
| `Pattern` | The pattern it matched for a pattern subscription, or `""` |
| `Payload` | The message as published, as a string |

The client reconnects a subscription on its own, but Redis does not buffer messages while the subscriber is disconnected. Messages published during a reconnect are lost. For guaranteed delivery, use a [queue](queues.md).

## Blocking commands

`BLPop(ctx, 5*time.Second, "uploads")` returns the list name and the item, or `redis.Nil` on timeout. It holds one pooled connection while it waits. Other requests use the rest of the pool, so you do not need a connection of your own. It can wait past the response timeout, and stops when its ctx ends.

## Lost connections

When Redis restarts or fails over, the client opens fresh connections for the commands that follow. A command whose connection fails is retried up to 3 times, writes included. A write that reached Redis before the drop may therefore run twice. Where a double count matters, prefer writes that are safe to repeat (`SET` over `INCR`).

## Adding connections at runtime

For URLs known only at runtime (like a team's own server):

```go
redis.From(ctx).Add("team:"+team.Slug, config.RedisConnection{URL: team.RedisURL})
keys, err := redis.Connection(ctx, "team:"+team.Slug).DBSize(ctx).Result()
```

- Later `redis.Connection` calls use the new settings. A client you got earlier, and the cache and session stores, keep talking to the old server until the app closes.
- Calling `Add` again with the same settings keeps the existing client, so it is safe on every request.
- Give each server its own name. Reusing a name for different servers opens a new pool every time the settings change.
- Added connections stay in memory. Call `redis.From(ctx).Remove(name)` when you retire one (for example after deleting the team). `Remove` closes the client, and any command still running on it fails.
