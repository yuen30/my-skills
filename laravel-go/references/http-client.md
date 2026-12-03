# HTTP client

`httpclient` is built on `net/http`. It adds timeouts, opt-in retries, errors you can return with `web.Fail`, and fakes for tests.

## Making requests

- `httpclient.Get` / `Post` / `Put` / `Patch` / `Delete` / `Head(ctx, url)`. Other methods: `Send(ctx, method, url)`.
- Always pass `r` (handler) or the received `ctx` (job, listener, command). The ctx carries the app's client, so config and test fakes apply.
- For goroutines, use `task.Run` and send with the ctx it gives ([tasks.md](tasks.md)).
- Sending reads the whole body.
- A 404 or 500 is not an error. `err` is non-nil only when the request couldn't be sent or got no response.

### Responses

`*httpclient.Response` has the fields `Status`, `Header`, `Body` and `URL` (final).

| Method | Returns |
| --- | --- |
| `Successful()` / `Redirect()` / `Failed()` | 2xx / 3xx / 4xx or 5xx |
| `ClientError()` / `ServerError()` | 4xx / 5xx |
| `Text()` | Body as a string |
| `JSON[T]()` | Decoded value, or an error |
| `EnsureSuccessful()` | `*StatusError` unless 2xx |

- `JSON[T]` uses `encoding/json/v2`, which matches names exactly. Give struct fields `json` tags. `map[string]any` works for a quick read.
- When you expect 2xx JSON, use `GetJSON[T]`, `PostJSON`, `PutJSON`, `PatchJSON`, `DeleteJSON`. They fail with `*StatusError` on non-2xx and decode.

### Request data

- `JSON(v)` sends a JSON body.
- `QueryParam(k, v)` or `Query(url.Values)` appends to any existing query.
- `Form(url.Values)`. `Body(bytes, contentType)`.
- `BodyFile(path, type)` streams from disk. A relative path resolves against the base path.

### Attaching files

- `Attach(field, attachment)` sends multipart. `Form` fields go along with it.
- `httpclient.AttachFile(path)` streams from disk. `httpclient.AttachData(data, "avatar.png")` sends in-memory bytes. `.As(name)` and `.WithMime(type)` override the guesses.
- Forward a user upload with `form.Photo.Attachment()`. It keeps the client's name and the sniffed content type.
- Forward it inside the handler. Never forward it in a queued job or `r.Background`: Laravel deletes uploads once the response is sent ([requests.md](requests.md)).

### Headers and auth

- `Header(k, v)` and `Headers(map)`. Each replaces an earlier header with the same name.
- `Accept(type)`, `AcceptJSON()`.
- `Token(t)` sends a bearer token. `BasicAuth(user, pass)`. For an API key header, use `Header("X-Api-Key", ...)`.
- Keep keys out of source. Read them in `services.New` with `env.String` and get them via `services.From(r)` ([services.md](services.md)).

## Reusable clients

Each option returns a new client and leaves the original unchanged, so a configured client is a template. Clients are goroutine-safe, so build them once in services:

```go
GitHub: httpclient.BaseURL("https://api.github.com").
	Token(env.String("GITHUB_TOKEN", "")).
	AcceptJSON().
	EnsureSuccessful(),
```

- Start templates from an `httpclient` package function (e.g. `BaseURL`), never from `httpclient.New`. Otherwise requests skip the app's client and tests can't fake them.
- Use relative URLs from a template: `github.Get(r, "/user")`.

### URL parameters

SECURITY: never build URLs from user input with `fmt.Sprintf`. A value like `../admin` changes the path. Use placeholders:

```go
httpclient.URLParameters("owner", "laravel", "repo", "framework").
	Get(r, "https://api.github.com/repos/{owner}/{repo}")
```

Each value is encoded as one path segment. `{+name}` inserts a value raw (e.g. a whole base URL), so use it only with trusted values.

## Timeouts and retries

- Defaults: 30s for the whole response, 10s to connect. Change them with `Timeout(d)` and `ConnectTimeout(d)`.
- A timeout returns `*httpclient.ConnectionError` with `Timeout()` true. The request also stops when ctx ends (e.g. the visitor leaves).
- `Retry(n, waits...)` retries on connect failure or non-2xx. Several waits are used in turn, then the last repeats. When every attempt fails, the last error is returned.
- On a 429 or 503 with `Retry-After` (seconds or a date), the client waits at least that long if it fits in the timeout or `TotalTimeout`. Otherwise it stops and returns the error.
- Each attempt has its own timeout. `TotalTimeout(d)` caps all attempts plus waits.
- `RetryWhen(func(err error, attempt int) bool)` retries only some failures. `attempt` counts from 1.

WARNING: a retry sends the same request again. Retry only requests that are safe to repeat: reads, or writes with an idempotency key.

## Errors

| Error | When |
| --- | --- |
| `*httpclient.ConnectionError` | No response: unreachable host, TLS failure, timeout |
| `*httpclient.StatusError` | Non-2xx with `EnsureSuccessful` or `Retry`. `Response` field holds the response |
| `*httpclient.DecodeError` | `JSON` couldn't decode the body |
| Other | Couldn't send (bad URL or header) |

- `EnsureSuccessful()` on the client, or `res.EnsureSuccessful()` on a response.
- Match errors with `errors.As` (e.g. `failed.Timeout()`, `status.Response.Status == http.StatusNotFound`).
- `web.Fail(err)` reports the error and returns 500. The report names the URL and the start of the body ([errors.md](errors.md)).

## Concurrent requests

- `task.Run(r, fns...)` runs requests at once. The first failure cancels the others' ctx.
- `task.Map(r, items, limit, fn)` caps how many run at once and keeps the results in input order.

## Streaming

- `Stream(ctx, method, url)` returns `*http.Response` once headers arrive. Always `defer res.Body.Close()`.
- While streaming, the timeout limits each wait for more body, not the whole body. A stalled stream fails its next read with `*ConnectionError`.
- Pipe to storage with `storage.Use("local").WriteStream(r, path, res.Body)` ([storage.md](storage.md)).
- SSE: `for event, err := range httpclient.Events(res.Body)`. Each event has `Data` and `event.JSON[T]()`.
- When relaying inside `web.StreamEvents`, close the upstream body in the stream func, because the handler returns first.

## Configuring the app's client

Defaults: 30s timeout, 10s connect, up to 10 redirects, `User-Agent: Laravel-Go/<version>`. Change them for every request with the `HTTP` option in `laravel.Options`:

```go
HTTP: func(client *httpclient.Client) *httpclient.Client {
	return client.Timeout(10 * time.Second).UserAgent("Acme/1.0").
		BeforeSending(func(req *http.Request) error { return nil }).
		AfterResponse(func(res *httpclient.Response) {})
},
```

- Build from the received client, not `httpclient.New`, or fakes break.
- `BeforeSending` runs in order before each attempt. An error fails the request.
- `AfterResponse` sees every response, including each retry and faked responses.
- A hook that signs the body reads it with `req.GetBody`, so the body is still there to send.
- SECURITY: a hook that adds credentials must check `req.URL.Host` first. Otherwise the credentials go to every host.

### Transport and dedicated clients

- `Transport(rt)` takes an `*http.Transport` (proxy, private CA, client cert) or any wrapping `http.RoundTripper`.
- `CheckRedirect(policy)` works like `http.Client`'s field. Return `http.ErrUseLastResponse` to follow no redirects.
- A client with its own transport keeps its own connections. Build it once in services, never per handler. Dedicated clients are still faked in tests.

## Logging and tracing

- Each request logs a `debug` line with method, URL, status and `duration_ms`, or the error (`LOG_LEVEL=debug`).
- URLs in logs and errors drop credentials and the query string.
- When traces are exported, each request plus its retries forms one span, and each attempt sends W3C `traceparent` ([observability.md](observability.md)).

## Testing

- `httpclienttest.New(client)` installs a fake per test app. Every request gets an empty 200 by default. A second `New` on the same client fails the test, so put all patterns on one fake.
- The fake also answers requests the test sends via `client.Context()`.
- `Respond(pattern, answer)`: the pattern matches anywhere in the URL and `*` is a wildcard. The first match wins.
- Answers: `httpclienttest.Status(n)`, `Text(s)`, `JSON(v)`, with `.WithStatus`, `.WithHeader`, `.WithBody`. `FailedConnection()` gives `*ConnectionError`.
- `NewSequence(a, b, ...)` answers in turn. When it runs out, requests fail with `httpclient.ErrNotFaked`, unless you set `.WhenEmpty(answer)`.
- `AnswerFunc(func(req *httpclienttest.Request) httpclienttest.Answer)` answers based on the request.
- Fakes go through hooks and retries, but skip the waits.
- To fake SSE, use `Text("data: ...\n\n").WithHeader("Content-Type", "text/event-stream")`.
- Asserts: `AssertSent(fn)`, `AssertNotSent(fn)`, `AssertSentCount(n)`, `AssertNothingSent()`. `Sent()` returns all requests. `Recorded()` pairs each request with its `Response` (nil if none).

| `*httpclienttest.Request` | |
| --- | --- |
| `Method`, `URL` (full, with query) | |
| `Header`, `HasHeader(name, value)` | Exact value |
| `Body`, `Data()` | Raw bytes; JSON object or form fields as a map |
| `JSON[T]()` | Decode the body |
| `Files`, `HasFile(field, name)` | Multipart files |

- An unmatched request gets an empty 200. `PreventStrayRequests()` makes it fail with `ErrNotFaked` and names the method and URL.
- `AllowStrayRequests(server.URL + "/*")` lets requests reach a local `httptest` server, e.g. to test streams that stall.
- NOTE: only Laravel's client is faked. SDKs with their own `http.Client` are not; point them at a test server instead.
