# Testing

Tests are ordinary Go tests. `tests.New(t)` builds the app from `bootstrap.Options()` (services included) and returns a `*laraveltest.Client`. Requests run through middleware, routing, handlers and error handling with no server.

```go
func TestTheWelcomePageRenders(t *testing.T) {
	client := tests.New(t)
	client.Get("/").AssertOK()
}
```

- Feature tests go in `tests/feature` (package `feature_test`), one file per area (`posts_test.go`). Tests for jobs, listeners and commands go there too.
- Pure functions (pricing, etc.) get plain Go tests beside the code, in the same package. They need no app.
- A failed assertion reports on `t` and the test continues. Assertions return the response, so chain them.
- Every `tests.New` builds an isolated app with its own services, clock, sessions and config. `t.Parallel()` is safe.
- When a handler starts background work (see [context.md](context.md)), the request returns only after that work finishes.

## `tests/tests.go`

`tests.New` prepends defaults, then calls `laraveltest.New(t, bootstrap.Options(), with...)`. Put what every test needs here. Each test passes only what it changes.

- `laraveltest.Env` defaults: `APP_ENV=testing`, `APP_DEBUG=true`, `BCRYPT_ROUNDS=4`, `BROADCAST_CONNECTION=discard`, `CACHE_STORE`/`FEATURE_STORE`/`SESSION_DRIVER`/`WORKFLOW_STORE=memory`, `INERTIA_SSR=false`, `MAIL_MAILER`/`SMS_SENDER=log`, `OTEL_SDK_DISABLED=true`, `QUEUE_CONNECTION=sync`.
- Also prepends `laraveltest.RefreshDatabase`.

Run: `go test ./...`, or `go test ./tests/feature -run Invitations`. App logs go to the test, so a failure shows each request and reported error. `-v` shows logs of passing tests. Add `-race` in CI.

## Configuration precedence

1. `.env` is read, and shell variables win over it. `.env.testing`, when present, replaces `.env`.
2. `APP_ENV` is forced to `testing`.
3. `laraveltest.Env` overrides from `tests/tests.go` apply.
4. Per-test `laraveltest.Env` options layer on top, in order. They reach Laravel config, your services' `env` and packages.

- A missing or empty var (e.g. `APP_KEY` in CI) gets a fresh `APP_KEY` and the same in-memory fallbacks.
- To let a `.env` value win, remove its entry from `tests/tests.go`.
- `"STRIPE_KEY": ""` clears an inherited var for one test.

## Requests

| Method | Sends |
|---|---|
| `Get`, `Delete`, `Head` | Path only (query string allowed) |
| `Post`, `Put`, `Patch` | Form `url.Values` (`nil` = no input). A failed validation redirects back. |
| `GetJSON`, `PostJSON`, `PutJSON`, `PatchJSON`, `DeleteJSON` | Asks for JSON. The body is any value. |
| `PostBody`, `PutBody`, `PatchBody` | Raw bytes plus a content type (e.g. a signed webhook) |
| `Do(req)` | An `*http.Request` from `httptest.NewRequest`, for any other method |
| `Upload(path, fields, files...)` | A multipart `POST` |

- Every request sends `Sec-Fetch-Site: same-origin`, so CSRF (see [state.md](state.md)) passes with no token.
- URLs: `client.Route`, `client.SignedRoute` and `client.TemporarySignedRoute`. Each fails the test on a bad name or bad params. See [urls.md](urls.md).
- `WithHeader(k, v)` and `WithToken(tok)` (sets `Authorization`) return a client that shares cookies.
- Requests come from `192.0.2.1`. `WithIP("203.0.113.7")` changes it, for proxy or rate-limit tests (see [middleware.md](middleware.md), [rate-limiting.md](rate-limiting.md)).
- Uploads: `webtest.File{Field, Name, Content}` (read fixtures from `testdata`), `webtest.FakeFile(field, name, kilobytes)` and `webtest.FakeImage(field, name, w, h)` (a valid PNG). `FakeFile` is all zeros, so `rule.Image` and `rule.Mimes` reject it.

## Cookies and sessions

The client acts as one browser. Its cookie jar persists across requests, so the session carries over.

- `WithSession(map[string]any{...})` starts a session with data in it.
- `AssertSessionHas(k, v)`, `AssertSessionMissing(k)`, `AssertSessionPresent(k)`, `AssertSessionWhere(k, func(T) bool)`. Keys take dot paths. These work only on routes with session middleware (`routes/web.go`). See [state.md](state.md).
- `WithCookie(name, plain)` takes the plain value, even for encrypted cookies.
- On the response: `AssertCookie` (the value before encryption), `AssertCookieExpired`, `AssertCookiePresent`, `AssertCookieMissing`.
- Clients made with `WithHeader`, `WithCookie`, `From` or `ActingAs` share the jar. `client.NewBrowser()` gives a second visitor or device with its own jar, on the same app, DB, clock and fakes. A second `tests.New` call does NOT do this: it builds a separate app, with a different key, tx and clock.

## Acting as a user

`client.ActingAs(&user)` returns a client whose requests are that user's. It skips request guards. Create the user with a factory (see [factories.md](factories.md)); the factory password is `password`.

`AssertAuthenticated()`, `AssertAuthenticatedAs(&user)` and `AssertGuest()` read the session the request left. A request sent with `ActingAs` counts as a guest there unless the handler logs someone in. See [authentication.md](authentication.md).

## Redirects

- The client follows redirects like a browser: a `GET` with the received cookies. `AssertRedirect` checks the sent request. Later assertions check the landing page, including flash.
- Validation and session assertions see the session as the sent request left it, before the redirect was followed.
- The client stops at an external redirect (e.g. a payment checkout) and returns it.
- `WithoutRedirects()` lets you check the redirect's own status and `Location`.
- `From("/sign-up")` sets `Referer`. Then use `AssertRedirectBack()`, `AssertRedirectBackWithErrors(fields...)` or `AssertRedirectBackWithoutErrors()`.
- `AssertSessionHasInput(k, v)` and `AssertSessionMissingInput(k)` check old input. Passwords are never flashed.

## Assertions

| Group | Assertions |
|---|---|
| Status | `AssertStatus(code)`, `AssertOK`, `AssertCreated`, `AssertAccepted`, `AssertNoContent` (204 + empty body), `AssertSuccessful`/`AssertClientError`/`AssertServerError` (2xx/4xx/5xx), `AssertBadRequest`, `AssertUnauthorized`, `AssertPaymentRequired`, `AssertForbidden`, `AssertNotFound`, `AssertMethodNotAllowed`, `AssertNotAcceptable`, `AssertRequestTimeout`, `AssertConflict`, `AssertGone`, `AssertUnsupportedMediaType`, `AssertUnprocessable`, `AssertFailedDependency`, `AssertTooManyRequests`, `AssertInternalServerError`, `AssertServiceUnavailable` |
| Redirect | `AssertRedirect(loc)`, `AssertRedirectContains(text)`, `AssertRedirectToRoute(name, params...)`, `AssertRedirectToSignedRoute(name, params...)` (valid, unexpired), the `AssertRedirectBack*` family. Without following redirects: `AssertMovedPermanently`, `AssertFound`, `AssertNotModified`, `AssertTemporaryRedirect`, `AssertPermanentRedirect` |
| Header / download | `AssertHeader(k, v)`, `AssertHeaderContains(k, text)`, `AssertHeaderPresent(k)`, `AssertHeaderMissing(k)`, `AssertDownload(name)` |
| Content | `AssertSee`/`AssertDontSee` (raw or template-escaped), `AssertSeeInOrder(texts...)`, `AssertSeeHTML`/`AssertDontSeeHTML` (exact markup) |
| Validation | `AssertInvalid(fields...)`, `AssertValid(fields...)` (no fields = all passed), `AssertInvalidMessage(field, text)`, and the bag variants `AssertInvalidIn`, `AssertInvalidMessageIn`, `AssertValidIn`. Errors come from a 422 JSON body or the session. See [validation.md](validation.md). |

For anything else, read `res.Status`, `res.Header` and `res.Body`. `res.Cookie(name)` returns the decrypted value. `res.JSON[T]()` decodes the body. `res.Request.Route().Name` names the route that answered. Report with `t.Errorf`.

## JSON APIs

- `AssertJSON(v)` checks a subset. Unmentioned object keys are ignored. Lists compare in order from the first item; extra trailing items are ignored. A failure names the first differing path (`data.1.name`).
- `AssertJSONPath("data.0.name", v)` and `AssertJSONCount(path, n)` (`""` = the root). `AssertJSONPathWhere(path, func(T) bool)`, `AssertJSONMissingPath(path)`.
- `AssertExactJSON` matches the whole body. `AssertSimilarJSON` accepts lists in any order.
- `AssertJSONFragment(obj)` matches an object anywhere in the body. `AssertJSONMissing(obj)` asserts it appears nowhere.
- `AssertJSONStructure(...)`: a list names required keys, a map nests, and `"*"` applies to every list item. `AssertExactJSONStructure` also fails on unnamed keys.
- `JSON[T]()` fails the test on invalid JSON. A field matches only its exact key, so give fields `json` tags.

### Fluent: `AssertJSONMatches(func(j *webtest.JSON))`

It fails if any body key is left unchecked, unless you call `Etc()`. This catches newly leaked fields, such as a sensitive column.

| Method | Checks |
|---|---|
| `Has`, `HasAny`, `Missing` | A path has a value, one of several paths does, or the path has none |
| `Equals(path, want)` | Value |
| `Where(path, func(T) bool)` | Custom check |
| `Contains(path, item)` | A list or object holds the item |
| `Count`, `CountBetween` | Item count |
| `Scope`, `First`, `Each` | A nested check at a path, on the first item, or on each item |
| `Etc()` | Allow unchecked keys |

## Inertia, views, head

- Inertia: `AssertInertia(component)`, `AssertProp(path, v)`, `AssertPropMissing(path)`. See [inertia.md](inertia.md) for deferred props, flash, partial reloads and `AssertInertiaMatches`.
- Views: `AssertViewIs(name)`, and `AssertViewHas(path, v)` over map keys, exported fields, zero-argument exported methods and slice indexes (`Posts.Items.0.Title`). `AssertRenders`: see [views.md](views.md).
- Head: `AssertTitle`, `AssertMeta(name, v)` and `AssertMetaMissing` work for both HTML and Inertia. See [head.md](head.md).

## Errors

- `AssertError(target)` works like `errors.Is`. `AssertErrorWhere(func(*MyErr) bool)` works like `errors.As`.
- `AssertReported`, `AssertNotReported` and `AssertNothingReported` cover errors the request failed with, plus `r.Report` calls.
- For errors reported outside a request (`laravel.Report` from a job), call `AssertReported` on the client. See [errors.md](errors.md).

## Database

`laraveltest.RefreshDatabase`:
- Gives each test package its own numbered copy of the DB (`laravel_test_1`, `laravel_test_2`, ...), never the DB that `DATABASE_URL` names, so packages run concurrently.
- On PG and MySQL, the DB user needs permission to create databases. On SQLite, each client gets an in-memory DB.
- Copies persist between runs. A copy is rebuilt from the migrations (see [migrations.md](migrations.md)) when code or tests change. A squashed schema file loads first, then only newer migrations run.
- Remove it from `tests/tests.go` if the app has no DB.

Each client runs in a transaction that is never committed. Requests, factories and `client.Context()` code share it. App transactions become savepoints.
- Auto-increment IDs keep counting across tests. Assert returned IDs, never `1`.
- Create tables in migrations, never in tests. On MySQL, DDL commits the tx.
- Other connections (e.g. a worker you started yourself) can't see the test's rows.

Seeding (see [seeding.md](seeding.md)):
- Prefer factories: `client.Create`, `client.CreateMany`.
- `client.Seed("posts")` runs inside the tx. With no names it runs every seeder.
- `laraveltest.SeedOnce("roles")` goes in `tests.New`. It runs after each copy rebuild, its rows are committed, and it runs without the test's fakes. Every test in a package must use the same `SeedOnce`; a mismatch fails and names the seeders.
- `Seed` and `SeedOnce` both require `RefreshDatabase`.

| Client assertion | Checks |
|---|---|
| `AssertDatabaseHas(table, db.Values)` / `AssertDatabaseMissing` | A row with all values exists / does not exist (`nil` = NULL). On failure, shows the first rows. |
| `AssertDatabaseCount(table, n)`, `AssertDatabaseEmpty(table)` | Row count |
| `AssertModelExists(&m)`, `AssertModelMissing(&m)` | By ID |

For a named connection, use `client.OnConnection("reporting").AssertDatabaseCount(...)` (see [database.md](database.md)). For dates and computed values, load the row with `model.Find(client.Context(), id)` and check its fields.

## Fakes

Build the client, then call `<pkg>test.New(client)`. It installs the fake in that app and returns it. Assert after the request.

- `broadcasttest` ([broadcasting.md](broadcasting.md)), `eventtest` ([events.md](events.md)), `httpclienttest` ([http-client.md](http-client.md)), `mailtest` ([mail.md](mail.md)), `notificationtest` ([notifications.md](notifications.md)), `processtest` ([processes.md](processes.md)), `queuetest` ([queues.md](queues.md)), `slacktest` ([slack.md](slack.md)), `smstest` ([sms.md](sms.md)).
- Fakes that change reads: `laraveltest.FakeDisk("public")` ([storage.md](storage.md)) and `feature.Fake(client.Context(), features.NewAPI, true)` ([features.md](features.md)).

NOTE: an app holds one fake of each kind. A second `New` from the same package on the same client fails the test. Keep the fake the first call returned.

## Replacing dependencies

Handlers get services from `services.From(ctx)` (see [services.md](services.md)). In a test, assign a replacement: `services.From(client.Context()).Billing = billingClient`. Each test has its own app, so there is nothing to restore.

- For services that use Laravel's HTTP client, use `httpclienttest`.
- For SDKs that make their own requests, start `httptest.NewServer` and point the client's base URL at it.
- For interface services, write a small fake type that records calls.

WARNING: replace a service before the first request that uses it. Never change it while a request is running.

## Time travel

| Method | Effect |
|---|---|
| `Travel(d)` | Move forward by a `time.Duration` |
| `TravelTo(t)` | Go to a time. For months: `client.TravelTo(client.Now().AddDate(0, 1, 0))` |
| `Now()` | The app's current time, for building comparable times |
| `Freeze()` / `FreezeSecond()` | Stop time now / at the start of the current second (matches DB second precision) |
| `TravelBack()` | Return to the present |

After travelling, time stands still until `TravelBack`. These methods return the client, so chain a request. The moved clock affects sessions, cache, signed URLs, rate limits, delayed jobs and model timestamps. Each app has its own clock. App code must read time with `date.Now(ctx)`, never `time.Now()`.

## Calling code directly

To test a listener, hook or helper directly, pass `client.Context()`. It carries the app's config, services and fakes, plus the client's tx. For code that reads `auth.User`, pass `client.ActingAs(&user).Context()`. To run one queued-job attempt through its middleware, use `client.Attempt` (see [queues.md](queues.md)).

NOTE: `t.Context()` and `context.Background()` carry no app. Laravel functions panic on them and name the context to pass.

## Console commands

`client.Command("posts:prune --days=30")` runs the command line (as typed after `laravel`) in the client's app and tx. See [console.md](console.md).

- `AssertSuccessful()`.
- Stdout (`Line`, `Table`): `AssertOutputContains` and `AssertOutputMissing`.
- Stderr (`Info`, `Success`, `Warn`, `Error` and the error `Run` returns): `AssertErrorOutputContains` and `AssertErrorOutputMissing`. `AssertNoOutput` checks both are empty.
- Answer prompts in order: `client.Command("user:create", laraveltest.Answer("What is the user's name?", "Taylor"), ...)`.
