Read when go.mod requires github.com/gofiber/fiber (v3 guidance; flag v2).

# Go Fiber v3

Check `grep gofiber/fiber go.mod`. Guidance targets `github.com/gofiber/fiber/v3`; if v2 (or other major), flag the mismatch instead of assuming v3. Docs: `https://docs.gofiber.io`. Migration CLI: `fiber migrate --to v3` (needs a recent Go; check the module's `go` directive). Layout: use the `project-structure` skill (references/go-fiber.md).

## v2 -> v3 breaking changes (never write v2 code in a v3 project)

| v2 | v3 |
|----|----|
| `func(c *fiber.Ctx) error` | `func(c fiber.Ctx) error` (Ctx is an interface; pointer will not compile) |
| `c.BodyParser/QueryParser/ParamsParser(&s)` | `c.Bind().Body/Query/URI(&s)` (also `Header`, `Cookie`; chainable) |
| `c.Locals("requestid").(string)` | `requestid.FromContext(c)`, `session.FromContext(c)`, `jwtware.FromContext(c)` |
| `app.Listen(":3000")` | `app.Listen(":3000", fiber.ListenConfig{...})` (prefork, TLS, graceful shutdown options moved there) |
| plaintext `basicauth` users | hashed passwords only (bcrypt) |

Migration order: run the CLI, replace `*fiber.Ctx` -> `fiber.Ctx` and parsers -> `Bind()`, swap `Locals` for `FromContext`, add session release, hash BasicAuth passwords. Verify signatures against the docs; the CLI does not catch everything.

## Rules and pitfalls

- Ctx is pooled/reused. Never keep `c` (or strings/byte slices from it, e.g. `c.Params`, `c.Body()`) after the handler returns or in goroutines; copy first (`utils.CopyString`, `bytes.Clone`) or enable `Immutable` knowingly. Pass `c.Context()` / extracted values to goroutines.
- Sessions: when you obtain a session handle manually, release it (`defer sess.Release()`); leaks exhaust the pool. Check the session middleware docs for the installed version to see whether the middleware already manages release.
- Custom context: embed the `fiber.Ctx` interface in your struct and register via `fiber.Config{NewCtx: ...}`.
- Net/http interop: `fiber.FromHTTPHandler`/`adaptor.HTTPMiddleware` exist; do not rewrite net/http middleware.
- Timeout middleware abandons the handler on timeout (408); the handler goroutine may keep running, so make it context-aware.
- New v3 features exist (route chaining, domain routing, services registry, rebuilt client with hooks/cookie jar, CBOR/MsgPack binding, retry addon). Their API shapes changed between pre-releases: read the docs for the installed version, do not recall from memory.
- Always return errors from handlers (`return c.Status(...).JSON(...)`); a global `ErrorHandler` in `fiber.Config` maps domain errors to responses.
