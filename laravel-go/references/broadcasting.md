# Broadcasting

Laravel publishes broadcast events to a Reverb server, which holds the users' WebSocket connections. Each event goes to one or more named channels. Pages subscribe with Laravel Echo or Inertia [live props](inertia.md).

- Public channel: anyone may subscribe.
- Private channel: your app authorizes each subscription.
- Presence channel: authorized, and subscribers also see who else is subscribed.

## Configuration

| `BROADCAST_CONNECTION` | Behavior |
|---|---|
| `reverb` | Publishes to a Reverb server. |
| `log` | Logs event name, channels and payload instead. New apps use this locally. |
| `discard` | Drops broadcasts without logging. Used when the variable is unset. |

Only Reverb can sign subscriptions. With `log` or `discard`, every private or presence subscription gets a `403`, even when your callback allows it. To try private channels, run Reverb locally and use `reverb`.

```ini
BROADCAST_CONNECTION=reverb
REVERB_APP_ID=my-app
REVERB_APP_KEY=my-key
REVERB_APP_SECRET=my-secret
REVERB_HOST=localhost
REVERB_PORT=8080
REVERB_SCHEME=http
```

- The local server reads the same `REVERB_APP_*` vars as the `reverb` connection.
- SECURITY: keep `REVERB_APP_SECRET` on the server. The browser only needs the app key.
- Broadcasts go through the queue. Locally you need the app, a queue worker and the Reverb server. `laravel dev` starts the app and worker, so run `laravel reverb:start` in a second terminal. See [install-dev.md](install-dev.md).
- Production: use Laravel Cloud's managed Reverb, not `reverb:start`. See [deployment.md](deployment.md).
- `BROADCAST_QUEUE_CONNECTION` and `BROADCAST_QUEUE` pick the queue. They default to the app's default connection and queue.

## Broadcasting events

Give any event a `BroadcastOn() []broadcast.Channel` method, then dispatch it as usual with `event.Dispatch(r, events.OrderShipped{...})`.

- Laravel broadcasts before it runs the listeners.
- A failed broadcast does not stop the listeners, so a Reverb outage does not cost the tracking email.
- `event.Dispatch` returns the broadcast error joined with any listener errors.

### Channels

- `broadcast.Public(name)`, `broadcast.Private(name)` and `broadcast.Presence(name)`.
- The name has no `private-` or `presence-` prefix. `broadcast.Private("orders.42")` publishes to `private-orders.42`.
- Return several channels to broadcast on all of them.
- Separate name parts with dots. Names may contain only letters, digits and `_ - = @ , . ;`.
- Use private channels for per-user or per-order data, because anyone can subscribe to a public channel.

### Payload

- The payload is the event's JSON encoding. A tag renames a field, `json:"-"` omits it, and unexported fields are never sent.
- Every subscriber on a channel gets the same payload. Include only data every authorized subscriber may see.

### Custom broadcasts

| Optional method | Effect |
|---|---|
| `BroadcastWith() any` | The payload. Must encode as a JSON object. |
| `BroadcastAs() string` | The event name. The default is the type name, e.g. `OrderUpdated`. |
| `BroadcastWhen() bool` | `false` skips the broadcast. |
| `BroadcastProps() any` | New values for Inertia live props. See [inertia.md](inertia.md). |

- With `BroadcastWhen` false, or no channels from `BroadcastOn`, the broadcast is skipped but listeners still run.
- In Echo, prefix a custom name that has dots with a leading dot: `'.order.updated'`.
- Props travel in the payload, so every subscriber receives them too.

## Authorizing subscriptions

Register channels in `routes/channels.go`. `bootstrap/app.go` passes it as `Routes.Channels`, and Laravel serves Echo's requests at `POST /broadcasting/auth`.

```go
func Channels(channel *routing.Channels) {
	channel.Private("orders.{order}", order) // func(r *web.Request) (bool, error)
	channel.Presence("teams.{team}", team)   // func(r *web.Request) (*broadcast.Member, error)
}
```

- The callback gets the request, so it reads the user and params like a handler. See [routing.md](routing.md).
- Patterns omit the prefix. Each `{param}` matches one dot-separated segment. Read it with `r.PathValue` or `model.FromRoute`.
- Private: return `true` to allow, `false` to deny.
- Presence: return `&broadcast.Member{ID: ..., Info: ...}` to allow, or `nil` to deny. Other subscribers see `Info`.
- SECURITY: build `Info` from the signed-in user, never from request input. Include only fields every subscriber may see.
- An error that would give `401`, `403` or `404` (`auth.Authenticated(r)`, `auth.Authorize`, a missing model) refuses the subscription with `403`, not a login redirect. Other errors fail the request like a handler error. Laravel logs the reason with the channel name.
- Browsers cannot subscribe to a private or presence channel that is not registered.
- New apps ship a sample `example-channel` that returns `true`. Replace it.

> WARNING: registering a channel does not require authentication. A callback that returns `true` without checking the user lets guests subscribe.

## Receiving broadcasts

If a page only needs to reload or update props, use Inertia live props instead of Echo listeners.

```shell
npm install @laravel/echo-react laravel-echo pusher-js
```

Reverb speaks the Pusher protocol. Expose only the key to Vite (see [vite.md](vite.md)):

```ini
VITE_REVERB_APP_KEY="${REVERB_APP_KEY}"
VITE_REVERB_HOST="${REVERB_HOST}"
VITE_REVERB_PORT="${REVERB_PORT}"
VITE_REVERB_SCHEME="${REVERB_SCHEME}"
```

Configure once in `resources/js/app.tsx` with `configureEcho({ broadcaster: 'reverb', namespace: false })`. `namespace: false` removes Echo's default `App.Events` prefix, so you listen by the exact name, like `'OrderShipped'`. Then run `npm run build`, or `laravel dev` locally.

| Hook | Use |
|---|---|
| `useEcho(channel, event, cb)` | Private channel. Authorizes automatically and leaves on unmount. `event` may be an array. Type the payload with `useEcho<T>(...)`. Returns `stopListening`, `listen` and `leaveChannel`. |
| `useEchoPublic(channel, event, cb)` | Public channel. |
| `useEchoPresence(channel)` | Presence channel. Returns `channel()`, which takes `here` (the current members), `joining` and `leaving` callbacks. Each member is the callback's `Info`. |
| `useConnectionStatus()` | `connected`, `connecting`, `reconnecting`, `disconnected` or `failed`. |

- Client events: `channel()?.whisper('typing', data)` and `listenForWhisper('typing', cb)`. They go through Reverb, not your server, and work only on private and presence channels.

> WARNING: even with `namespace: false`, Echo turns dots in an event name into backslashes. Prefix dotted names with a leading dot: `'.export.progress'`.

## Dispatch options

- To skip the tab that triggered the change, use `event.Dispatch(broadcast.ToOthers(r), ...)`. It reads `X-Socket-ID` and excludes only that tab. With no socket ID, nobody is excluded.
- Inertia: call `socketId.resolveUsing(() => echo().socketId())` in `app.tsx`, so every request sends the socket ID.
- `fetch`: read the socket ID from Echo's `useSocketId` hook and send it as `X-Socket-ID`.
- Outside a request, e.g. in a job: `broadcast.ExceptSocket(ctx, "123.456")`.

| Optional event method | Effect |
|---|---|
| `BroadcastVia() string` | Publishes through a named connection in `cfg.Broadcasting.Connections`. |
| `BroadcastQueue() (connection, queue string)` | Delivers through the given queue connection or queue. An empty string keeps the default. |

## One-off broadcasts

Publish without an event type, e.g. export progress from a job:

```go
broadcast.Send(ctx, broadcast.Private(fmt.Sprintf("exports.%d", id)), "export.progress", map[string]any{"percent": 75})
```

- The payload must encode as a JSON object.
- `Send` delivers through the queue. `SendNow` publishes immediately.
- Both skip a tab when given the context from `ToOthers` or `ExceptSocket`.
- To pick a connection or queue, start with `broadcast.Via`, `broadcast.OnConnection` or `broadcast.OnQueue`, e.g. `broadcast.OnQueue("exports").Send(...)`.
- No application event is dispatched, so no listeners run.

## Queues and transactions

- Dispatch prepares channels and payload, then queues a job to publish them.
- If Reverb is unreachable, the job retries. If Reverb rejects the broadcast (e.g. a bad `REVERB_APP_SECRET`), the job fails at once with Reverb's message.
- Inside a database transaction, the broadcast waits for the outermost commit. A rollback discards it.
- A `BroadcastNow() bool` method that returns `true` publishes without the queue and returns Reverb's error directly. Inside a transaction it still waits for the commit. If it fails then, the data stays committed and `db.Transaction` reports a `*db.AfterCommitError`.
- Prefer the queue, so a Reverb outage does not fail requests. Use `BroadcastNow` only when updates cannot wait for a worker.

## Testing

`broadcasts := broadcasttest.New(client)` records broadcasts in memory instead of queueing or publishing them. Listeners still run.

- `broadcasts.AssertBroadcasted(func(e events.OrderShipped, b broadcasttest.Broadcast) bool {...})`, or by type only: `AssertBroadcasted[events.OrderShipped]()`.
- `b.Channels` holds the channels. `b.Payload()` decodes into `map[string]any`, where numbers are `float64`. `b.JSON[T]()` decodes into a struct.
- Also: `AssertBroadcastedTimes`, `AssertNotBroadcasted`, `AssertNothingBroadcasted`.
- One-off broadcasts: `broadcasts.Named("export.progress")`.
- An event fake records the event without broadcasting it, so use `broadcasttest.New` alone to test broadcasts.
- If the test fakes the queue, also install the broadcast fake. Otherwise the queue fake holds each broadcast job without running it.
