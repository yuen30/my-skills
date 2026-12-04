Read when the project is Laravel (artisan, app/Models) and you touch Eloquent models, migrations or queries.

# Eloquent ORM

Detect Laravel version first (`php artisan --version`; see `abe-framework` laravel reference). Docs: `https://laravel.com/docs/<major>.x/eloquent`.

## Migrations (data-loss safeguards)

- `migrate:fresh`, `migrate:refresh`, `migrate:reset`, `db:wipe` drop data: ห้ามรันบน staging/production.
- `php artisan migrate --pretend` shows SQL before running.
- Changing/renaming columns on large tables locks them; plan a window.
- Add FK constraints with explicit `restrictOnDelete()`/`cascadeOnDelete()` intent; index FKs and composite query patterns.

## Rules and pitfalls

- `$fillable` allowlist always; never `$guarded = []`. Use `$hidden` for internal fields; never `$request->all()` into `create`.
- `casts()` method (Laravel 11+/10+), `$casts` array still works on older. Backed enums, `decimal:2`, `immutable_datetime`. Money as decimal casts or integer minor units, never float.
- Primary keys: ULID or UUID per the user's answer (SKILL.md rule). ULID: `HasUlids`, `ulid('id')->primary()`, `foreignUlid`. UUID: `HasUuids`, `uuid('id')->primary()`, `foreignUuid`. Both set `$incrementing`/`keyType` themselves; never `id()`/`bigIncrements`.
- Start with `Model::query()` (static-analysis friendly).
- N+1: `with()`, `withCount()`, `withSum()`, `withExists()`, `load()`; `with('rel:id,name')` must include the key/FK. Enable `Model::preventLazyLoading(! app()->isProduction())` in `AppServiceProvider::boot()`. Large sets: `chunkById()`/`lazyById()`/`cursor()`, not `all()`.
- Query Builder (`DB::table`) is ORM-side and allowed for reports/aggregates; no `DB::select`/`DB::statement`/`whereRaw`/`selectRaw` without user approval (see SKILL.md). It returns `stdClass`, skips casts/events/scopes.
- Bulk `Model::query()->update()/delete()` skips model events and observers; so does `insert`/`upsert`. Do not rely on observers for those paths.
- Observers/model events: light side effects only (slug, audit, dispatch). Business rules belong in Domain/Application. Dispatch queued jobs after commit (`afterCommit`).
- Global scopes (`#[ScopedBy]`) apply silently, including to relation queries and soft deletes; tenant scopes are a security control, so test `withoutGlobalScope` paths. `forceDelete()` is destructive.
- Repositories: adapter maps Eloquent model to domain entity (mapper); never return Models across the layer; controllers never call Eloquent directly.
- Transactions: `DB::transaction(fn, attempts: 3)` orchestrated from the Application layer (retries on deadlock; closure must be idempotent).
- Factories: states per scenario; seeders idempotent with `updateOrCreate`.
