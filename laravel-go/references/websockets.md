# WebSockets (Reverb)

`laravel reverb:start` is a **local development** WebSocket server for [broadcasting](broadcasting.md) and Echo. In production, use managed Reverb on Laravel Cloud.

## Pusher protocol

Reverb speaks the Pusher protocol, so Echo, `pusher-js` and other Pusher clients connect without adapters. Moving to Cloud means changing env vars only.

| Channel | Name | Notes |
|---|---|---|
| Public | any | No auth. |
| Private | `private-*` | Callback in `routes/channels.go` returns `true`/`false`. |
| Presence | `presence-*` | Returns `*broadcast.Member`. Members get the current list plus join/leave notices. |
| Cache | `cache-*`, `private-cache-*`, `presence-cache-*` | The last event replays to new subscribers. |
| Client events | `client-*` | Browser-to-browser `whisper` on private/presence channels. No HTTP request to the app. |

- Reverb needs no DB or session access.
- On a private/presence subscribe, Echo calls `POST /broadcasting/auth` on the app. The app signs the answer with `REVERB_APP_SECRET`, and Reverb verifies it.
- The app signs its publish requests with the same secret.

## Credentials

```ini
REVERB_APP_ID=my-app-id
REVERB_APP_KEY=my-app-key
REVERB_APP_SECRET=my-app-secret
```

- The `reverb` broadcast connection and `reverb:start` read the same 3 vars. All 3 are required, or `reverb:start` exits with an error.
- SECURITY: keep `REVERB_APP_SECRET` on the server. Browsers get only the key, as `VITE_REVERB_APP_KEY`. See [vite.md](vite.md).
- Enabling `BROADCAST_CONNECTION=reverb` and Echo is covered in [broadcasting.md](broadcasting.md).

## Address

| Var | Meaning |
|---|---|
| `REVERB_SERVER_HOST`, `REVERB_SERVER_PORT` | Where `reverb:start` **binds**. Defaults `0.0.0.0`, `8080`. |
| `REVERB_HOST`, `REVERB_PORT` | Where the app and browsers **connect** (for example `localhost:8080`). |
| `REVERB_SERVER_PATH` | Route prefix such as `/reverb`, for a proxy that forwards a subpath. Empty by default. |
| `REVERB_MAX_REQUEST_SIZE` | Largest HTTP API body in bytes. Default `10000`. Bigger bodies get `413`. |

## TLS

HTTPS pages block `ws://`. Have Reverb serve `wss://` directly:

```shell
mkcert -install
mkcert localhost
```

```ini
REVERB_SERVER_TLS_CERT=localhost.pem
REVERB_SERVER_TLS_KEY=localhost-key.pem
REVERB_HOST=localhost
REVERB_SCHEME=https
```

- The broadcaster trusts the OS certificate store, so one locally trusted CA works for both the browser and the app.
- With a cert set, the port accepts TLS only, and Reverb prints `Reverb running at wss://...`.
- Relative paths resolve against the base path. The cert file may include intermediates after the server cert.
- `REVERB_SERVER_TLS_KEY` is optional when the key is in the cert file. With no key anywhere, Reverb exits and tells you to set it.

## Origins

- `REVERB_APP_ALLOWED_ORIGINS` defaults to `*` (any origin).
- Set it to comma-separated hostnames, for example `localhost,*.myapp.test`. Use no scheme and no port.
- `*` matches any characters. `*.myapp.test` allows `http://app.myapp.test:5173`.
- `*.myapp.test` rejects `https://myapp.test` and requests without an `Origin` header.

## Timeouts and limits

| Var | Default | Purpose |
|---|---|---|
| `REVERB_APP_PING_INTERVAL` | `60` | Seconds of silence before Reverb pings. The same silence again closes the connection. |
| `REVERB_APP_ACTIVITY_TIMEOUT` | `30` | Seconds the browser waits before it pings. |
| `REVERB_APP_MAX_MESSAGE_SIZE` | `10000` | Max browser message, bytes. |
| `REVERB_APP_MAX_CONNECTIONS` | none | Max open connections. |
| `REVERB_APP_MAX_CHANNELS_PER_CONNECTION` | `1000` | Max subscriptions per connection. |

## Client events

`REVERB_APP_ACCEPT_CLIENT_EVENTS_FROM` controls who may send client events:

| Value | Who may send |
|---|---|
| `members` (default) | Only subscribers. On presence channels Reverb attaches the sender's `user_id`, so a member cannot impersonate another. |
| `all` | Any open connection. |
| `none` | Nobody. Each event gets an error. |

## Rate limiting (off by default)

```ini
REVERB_APP_RATE_LIMITING_ENABLED=true
REVERB_APP_RATE_LIMIT_MAX_ATTEMPTS=60
REVERB_APP_RATE_LIMIT_DECAY_SECONDS=60
REVERB_APP_RATE_LIMIT_TERMINATE=false
```

- The window starts at a connection's first message.
- Over the limit, Reverb sends an error and keeps the connection open. Set `TERMINATE=true` to close it instead.

## Several apps

`cfg.Reverb` already holds the `.env` app when `configure` runs. Add more apps there:

```go
admin := config.NewReverbApp(env.Require("ADMIN_REVERB_APP_ID"), env.Require("ADMIN_REVERB_APP_KEY"), env.Require("ADMIN_REVERB_APP_SECRET"))
admin.AllowedOrigins = []string{"admin.myapp.test"}
admin.ClientEvents = config.ClientEventsFromNone
cfg.Reverb.Apps = append(cfg.Reverb.Apps, admin)
```

## Run

- `laravel reverb:start` serves on `0.0.0.0:8080` by default. Ctrl+C closes connections, then exits.
- One-run overrides: `--host=127.0.0.1 --port=9000` and `--path=/reverb`.
- `--debug` prints opens and closes, subscriptions, whispers, published events with recipient counts, and protocol errors.
- Broadcasts go through the queue by default, so run a queue worker too. `laravel dev` starts the server, worker and Vite. See [queues.md](queues.md) and [install-dev.md](install-dev.md).

## Production

- `reverb:start` runs as one process with in-memory state. It does not scale across servers. Never deploy it.
- Point `REVERB_APP_ID`, `REVERB_APP_KEY`, `REVERB_APP_SECRET`, `REVERB_HOST`, `REVERB_PORT` and `REVERB_SCHEME` at the Laravel Cloud Reverb cluster. See [deployment.md](deployment.md).
