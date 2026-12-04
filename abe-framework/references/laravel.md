Read when the project has artisan or laravel/framework in composer.json.

# Laravel

Never rely on memorized version behavior. Detect the installed major, then derive facts from the official docs for that major.

## Detect version / docs

- `composer show laravel/framework | grep versions` (installed; composer.json has only the constraint). Docs: `https://laravel.com/docs/<major>.x/<page>`; upgrade diff: `upgrade.md` between `laravel/docs` branches.
- If the installed major is not 13, the 12 -> 13 section does not apply; derive fresh.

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
- Medium: default cache/session-cookie prefix is hyphenated; set `CACHE_PREFIX`/`REDIS_PREFIX`/`SESSION_COOKIE` explicitly or sessions and cache are invalidated on deploy.
