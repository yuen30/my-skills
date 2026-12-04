Read when the project has artisan or laravel/framework in composer.json.

# Laravel

Never rely on memorized version behavior. Detect the installed major, then derive facts from the official docs for that major.

## Detect version / docs

- `php artisan --version` (runtime), `composer show laravel/framework | grep versions`; `composer.json` shows only the constraint. Check `php -v` against the major's PHP requirement.
- Support/PHP-version table: `https://laravel.com/docs/<major>.x/releases#support-policy` (not kept here; it goes stale).
- Docs repo `https://github.com/laravel/docs`, one branch per major (`13.x`, `12.x`, ...). Raw file: `https://raw.githubusercontent.com/laravel/docs/<major>.x/<file>.md`. Rendered: `https://laravel.com/docs/<major>.x/<page>`.
- Breaking changes for an upgrade: diff `upgrade.md` between branches, e.g. `git diff origin/12.x origin/13.x -- upgrade.md` in a shallow clone (`git clone --branch 13.x --depth 1 ...` into a temp dir), or read the "Upgrading To N.0" section. Laravel Boost (if installed) has an upgrade slash command.
- If the installed major is not 13, the section below does not apply; derive fresh.

## Layering conventions (project)

- Attributes (`#[Middleware]`, `#[Authorize]`, queue attributes) live in Presentation/Job classes. `#[Authorize]` only references a Policy ability; no authorization logic in the attribute. Keep dynamic/conditional authorization in an explicit use-case call.
- Queue attributes belong on the Job class, not Domain. Prefer them for new jobs; do not drive-by refactor existing property-based jobs.
- `Queue::route(...)` goes in a service provider `boot()` (Composition Root); per-dispatch `onQueue()` only for one-off overrides.
- JSON:API resources (`JsonApiResource`) only when consumers expect JSON:API; otherwise plain `JsonResource`. Build from Eloquent models or DTOs; never reach into Domain.
- Laravel AI SDK (`Laravel\Ai\*`) is an external integration: wrap behind an Application port with an Infrastructure adapter. Do not call it from controllers if the project uses ports/adapters.
- Vector search (`whereVectorSimilarTo`, embeddings) stays inside a Repository/search service; expose a domain-friendly method.
- `PreventRequestForgery(originOnly: true)`: enable only if the app is HTTPS-only in all environments (needs `Sec-Fetch-Site`) and cross-site POSTs (webhooks) are excluded via `except`. Decide in `bootstrap/app.php`.

## Laravel 12 -> 13 (historical; verify before reliance)

New in 13 that a model may not know: PHP 8.3+; `laravel/ai` SDK; `JsonApiResource`; `Queue::route()`; expanded PHP attributes (controllers: `#[Middleware]`, `#[WithoutMiddleware]`, `#[Authorize]`; jobs: `#[Tries]`, `#[Backoff]`, `#[Timeout]`, `#[FailOnTimeout]`, `#[MaxExceptions]`, `#[UniqueFor]`, `#[DebounceFor]`, `#[DeleteWhenMissingModels]`; resources: `#[PreserveKeys]`, `#[Collects]`, replacing `$preserveKeys`/`$collects`); `Cache::touch()`; vector search. Attribute config takes precedence over CLI flags (`#[Tries]` beats `--tries`).

Breaking changes:

- High: `VerifyCsrfToken` renamed `Illuminate\Foundation\Http\Middleware\PreventRequestForgery` (old class is a deprecated alias) and adds `Sec-Fetch-Site` origin verification. Update references and `validateCsrfTokens(...)` calls to `preventRequestForgery(...)`.
- Medium: `cache.serializable_classes` defaults to `false` (anti-deserialization hardening). If the app caches PHP objects, allow-list them explicitly.
- Medium: MySQL/MariaDB `upsert()` throws `InvalidArgumentException` when `uniqueBy` is empty.
- Low (grep before upgrade):
  - Default cache/session-cookie prefix is hyphenated; set `CACHE_PREFIX`/`REDIS_PREFIX`/`SESSION_COOKIE` explicitly to avoid invalidation on deploy.
  - `session.serialization` defaults to `json` in fresh skeletons; switching an existing app from `php` invalidates all sessions.
  - `Container::call()` respects nullable class param defaults (resolves `null`).
  - MySQL `DELETE ... JOIN` compiles `ORDER BY`/`LIMIT`; can raise `QueryException`.
  - Domain-scoped routes match before non-domain routes.
  - `QueueBusy->connection` renamed `connectionName`; `JobAttempted->exceptionOccurred` replaced by `->exception`.
  - `Queue` contract gained `pendingSize`, `delayedSize`, `reservedSize`, `creationTimeOfOldestPendingJob`; implement on custom drivers. Custom cache stores need `touch($key, $seconds)`.
  - Model instantiation during `boot()`/`boot*()` throws `LogicException`.
  - Polymorphic pivot table inference with custom pivot classes pluralizes; set `$table` explicitly.
  - `Manager::extend()` closures are bound to the manager (`$this` changed).
  - Password-reset mail subject changed; fix string-matching tests/translations.
  - `symfony/polyfill-php85` may define global `array_first()`/`array_last()` on PHP < 8.5; check conflicts with `laravel/helpers`.
