# Sessions, cookies and CSRF

All three live in the `web` middleware group (`EncryptCookies`, `StartSession`, `ValidateCSRFToken`). Routes in `api.go` are stateless: no session, unencrypted cookies, no CSRF check.

## Sessions

### Drivers

`SESSION_DRIVER` picks the store. New apps use `database`.

| Driver | Stores in |
|---|---|
| `database` | `sessions` table. Shared across servers, survives deploys. Best default. |
| `redis` | Redis/Valkey `default` connection (`REDIS_URL`) or `SESSION_CONNECTION`. A separate DB from the cache, so clearing the cache does not sign users out. |
| `file` | `storage/framework/sessions` |
| `cookie` | An encrypted cookie. The default when `SESSION_DRIVER` is unset. |
| `memory` | Process memory, cleared on restart. For tests. |

- `SESSION_LIFETIME` is idle minutes (default 120).
- `SESSION_ENCRYPT=true` encrypts the other drivers too. `cookie` is always encrypted.

| Variable | Sets | Default |
|---|---|---|
| `SESSION_COOKIE` | Cookie name | the app's name, as `laravel_session` |
| `SESSION_DOMAIN` | `Domain` | none |
| `SESSION_SECURE_COOKIE` | HTTPS only | when the request came over HTTPS |
| `SESSION_SAME_SITE` | `SameSite` | `lax` |
| `SESSION_EXPIRE_ON_CLOSE` | Ends when the browser closes | `false` |

- `cookie` driver limit: browsers ignore cookies over 4 KB, including flashed old input and errors. In debug mode and tests an oversized session fails the request. Store less or switch to `database`/`redis`.

### Database table

- New apps already create `sessions` in the first migration.
- Otherwise run `laravel make:migration create_sessions_table`. It adds the migration to `All` in `database/migrations/migrations.go`. In it, call `session.CreateTable(ctx)`.
- UUID user keys: build the table with `schema.Create` and `table.UUID("user_id")`.
- Rows record user ID, IP and user agent, for an "active devices" list.
- `SESSION_CONNECTION` and `SESSION_TABLE` change the connection and the table name.
- Expired rows are deleted on 2 of every 100 requests. Change it with `cfg.Session.Lottery = lottery.Odds(1, 50)` in `configure`.

### Using the session

- `r.Session()` in handlers and route middleware.
- It panics on routes without `StartSession` (e.g. `api`). Check `r.HasSession()` in middleware that may run there.
- The session is saved after the handler returns, before the body is sent. Change it before returning a `web.Stream`.

| Call | Does |
|---|---|
| `Value[T]("settings.theme")` | Typed read, dot notation. `ok` is false if missing or the wrong type. |
| `Get("status")` | Raw JSON-decoded value (`int` comes back `float64`, struct comes back `map[string]any`), or `nil` |
| `Has(key)` / `Exists(key)` | Present and not `nil` / key exists even if `nil` |
| `Pull[T](key)` | Typed read and remove |
| `All()` | Copy of every item |
| `Put("settings.theme", "dark")` | Store any JSON-encodable value. Dot notation builds nested objects. |
| `Flash(key, v)` | Keep for this and the next request. Or `web.Redirect(...).With(key, v)`. |
| `Reflash()` / `Keep("status", "error")` | Keep all / some flash data one more request |
| `Now(key, v)` | Flash for this request only |
| `Forget(keys...)` / `Flush()` | Remove keys / clear all. `Flush` keeps the CSRF token. |
| `Regenerate()` | New ID, keep data. Call it in a custom login flow (prevents session fixation). |
| `Invalidate()` | Clear data and give a new ID. Use it on logout. `auth.Logout` already calls it. |

- `Regenerate` and `Invalidate` also rotate the CSRF token.
- WARNING: with `database`/`redis` the old ID dies at once. The `cookie` driver keeps no server state, so a copied old cookie stays valid until it expires. Use a server-side driver when logout must revoke everywhere.

### Custom store

Implement `session.Store`:

- `Read(ctx, id) ([]byte, error)`: returns the payload, or `nil` with no error when missing or idle past its lifetime.
- `Write(ctx, id, payload, write session.Write) error`: when `write.Existing` is true, update only if the session still exists, so a session a logout destroyed stays destroyed. `write` also holds user ID, IP and user agent.
- `Destroy(ctx, id) error`.

Notes:

- Laravel encodes the payload and encrypts it when `SESSION_ENCRYPT` is set. Store and return it unchanged.
- Each method gets the request ctx, so `services.From(ctx)` works.
- Optional: `session.GarbageCollector` deletes expired sessions. `session.UserSessions` deletes a user's other sessions on password change.
- Register it in `Register` with `app.SessionStore("memcached", &sessions.MemcachedStore{...})`, then set `SESSION_DRIVER=memcached`. Tests stay on `memory`.

### Testing

```go
client.WithSession(map[string]any{"coupon": "WELCOME10"}).
	Post("/orders", url.Values{"product": {"42"}}).
	AssertSessionHas("status", "Order placed!").
	AssertSessionMissing("coupon")
```

`AssertSessionPresent` checks the key only.

## Cookies

- Read with `r.Cookie(name)`. It returns `*http.Cookie`, or `http.ErrNoCookie` when the cookie is missing or failed decryption.
- `r.Cookies()` returns all cookies.
- On `web` routes, values are already decrypted.
- Send with `.WithCookie(c)` on any response (redirects, views, JSON). It replaces a cookie with the same name, path and domain. Middleware may add cookies to the response from `next`.

| Function or field | Effect |
|---|---|
| `cookie.New(name, value, lifetime)` | `Max-Age` = lifetime (`time.Duration`). `0` = session cookie. |
| `cookie.Session(name, value)` | Until the browser closes |
| `cookie.Forever(name, value)` | 400 days, the browser maximum |
| `Expires` | Until a time, e.g. `date.EndOfDay(date.Now(r))` |
| `Path`, `Domain` | Where the browser sends it |
| `Secure` | HTTPS only |
| `HttpOnly` | Hidden from JS. On by default in `cookie` funcs. |
| `SameSite` | `http.SameSiteLaxMode`, `http.SameSiteStrictMode`, `http.SameSiteNoneMode` |

- Unset `Path`, `Domain`, `Secure` and `SameSite` inherit the session config.
- Delete with `.WithoutCookie("tour")`. If the cookie had a custom path or domain, build `cookie.Forget("tour")`, set the same `Path`/`Domain`, and attach it with `WithCookie`.

### Encryption

- `EncryptCookies` runs first in `web`. It encrypts outgoing cookies with `APP_KEY` and drops tampered incoming ones.
- WARNING: it only touches responses that pass back through it. Cookies set by global middleware go out unencrypted.
- To exempt a cookie (e.g. a theme that JS reads): `m.Replace(middleware.EncryptCookies{Except: []string{"theme"}})`, and set `HttpOnly = false` when you build it.
- WARNING: exempt only non-sensitive cookies. Visitors can read and change them. Treat the value as untrusted input.

### Testing

`client.WithCookie("theme", "dark")` sends a cookie. `AssertCookie("theme", "dark")` and `AssertCookieExpired("tour")` check what is sent back. They work with plain values, so no encryption is needed.

## CSRF

- `ValidateCSRFToken` (in `web`) checks every method except `GET`, `HEAD` and `OPTIONS`. Routes for those methods must not change data.
- Check order:
  1. If `Sec-Fetch-Site` says same origin, the request passes. Modern browsers send it over HTTPS.
  2. Otherwise the request must carry the session's token. A missing or wrong token gives 419.
- The token rotates on sign-in and sign-out. For Inertia's friendlier expired-page handling, see the Inertia guide.

### Sending the token

Old browsers and plain HTTP send no `Sec-Fetch-Site`, so always send the token:

- HTML form: `{{csrfField}}` renders a hidden `_token` input.
- Axios and Inertia: no work. `web` responses set an `XSRF-TOKEN` cookie, and these clients send it back as `X-XSRF-TOKEN`.
- `fetch`: put `<meta name="csrf-token" content="{{csrfToken}}">` in the layout, and send it as the `X-CSRF-TOKEN` header. Read the meta tag on each request, not once at load, because the token changes on sign-in.

### Excluding routes

- Webhooks: prefer `routes/api.go`, which has no CSRF check. Verify the provider's signature instead.
- In `web.go`, many URIs: `m.Replace(middleware.ValidateCSRFToken{Except: []string{"stripe/*", "webhooks/*"}})`.
- In `web.go`, one route: `.Without(middleware.ValidateCSRFToken{})`.

### Subdomains

A form on `dashboard.example.com` posting to `example.com` counts as same-site, not same-origin, so it needs a token. To let sibling subdomains through without one: `m.Replace(middleware.ValidateCSRFToken{AllowSameSite: true})`.
