---
name: laravel-rust
description: "Laravel for Rust (new beta framework by Laravel): PHP-to-Rust mapping for handlers, typed validated forms, typed models, routes, Inertia, queues, mail, cache, testing. Use when creating or reviewing Laravel for Rust code, porting a Laravel PHP idea to Rust, or when a project has a Rust crate depending on laravel."
---

# Laravel for Rust (beta)

A separate framework, not an auto-port of Laravel PHP. Laravel PHP stays fully maintained. Released 1 Dec 2026 as open source beta. Before 1.0, APIs and config can change. Laravel plans to call it stable after about 6–8 weeks of feedback.

## Step 0: Verify before writing code

Syntax below comes from two DCodeMania videos (sources 1 and 2). Source 2 clear frames are the primary reference. Neither is official.

1. Check the official docs at `laravel.com/rust/docs` (use `context7-auto-research` or `web-research`).
2. Check whether the framework ships official agent skills. If it does, prefer them over this file.
3. Confirm the installed version (`Cargo.lock`), then follow that version's docs.

## Install and first run (source 2)

Requires Rust 1.99+, Laravel's new CLI, Node.js, and Git.

```bash
curl -fsSL https://laravel.com/install.sh | sh
export PATH="$HOME/.laravel/bin:$PATH"
laravel --version              # must print "Laravel CLI ..." (e.g. 0.3.0)
laravel new chirper --rust     # creates app, installs frontend, compiles
laravel migrate
laravel serve                  # http://127.0.0.1:8000, health check: /up
```

An old Composer `Laravel Installer 5.32.0` on PATH is the wrong CLI. Put `~/.laravel/bin` first.

Built on Axum and Tokio. The whole app compiles to one binary, `target/release/<app>` (about 57 MB in the demo).

## Unverified / check first

- Full validation rule list (`required`, `max_length` seen in source 2; `email` seen in source 1 only)
- `props! {}`, `task::select`, `AuthUser`, `Redirect::intended`, `Redirect::route`, `inertia::render`
- Database drivers and migration file format
- Deploy target: Laravel Cloud and managed queues (claim from source 1, not re-checked)
- `#[laravel::input]` arguments beyond `fills = Model`

## Example: chirper (clear frames, source 2)

```rust
#[model]
pub struct Chirp { pub id: i64, pub message: String, pub created_at: Timestamp, pub updated_at: Timestamp }

pub fn routes(route: &mut Router) {
    route.get("/", welcome::show);
    route.get("/chirps/{chirp}", async |chirp: Chirp| chirp.message);
}

// src/http/handlers/chirps.rs
#[laravel::input(fills = Chirp)]
#[validate(anyone)]
pub struct StoreChirp {
    #[validate(required, max_length(255))]
    message: String,
}
pub async fn store(Valid(form): Valid<StoreChirp>) -> laravel::Result<Json<Chirp>> { ... }

pub async fn index() -> laravel::Result<Json<Vec<Chirp>>> {
    let chirps = Chirp::query().order_by(Chirp::created_at.desc()).get().await?;
    Ok(Json(chirps))
}
```

## Approximate example (low-res frames, source 1, verify before use)

Source 1 appeared to show `#[laravel::form]` and `max_length = 120`. Source 2 clear frames show `#[laravel::input(fills = ...)]` and `max_length(255)`. Confirm against the docs.

```rust
// src/routes/web.rs
pub fn routes(route: &mut Router) {
    route.redirect("/", "/dashboard");
    route.middleware(RedirectIfAuthenticated).group(|route| {
        route.get("/login", auth::show_login);
        route.post("/login", auth::login);
    });
    route.middleware(Authenticate).group(|route| {
        route.get("/dashboard", dashboard::show);
        route.post("/campaigns", campaigns::store);
        route.post("/logout", auth::logout);
    });
}

// src/http/handlers/auth.rs
#[laravel::form]
#[validate(anyone)]
pub struct Login {
    #[validate(required, email)] email: String,
    #[validate(required)] password: Password, // never serialized to user
    #[serde(default)] remember: bool,
}

pub async fn login(auth: AuthUser, Valid(form): Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password).remember(form.remember).await?;
    Ok(Redirect::intended(dashboard::show, ()))
}
```

## Rules

- Layout: handlers in `src/http/handlers/` (many per file, grouped in `mod.rs` and `features/`). Middleware in `src/http/middleware/mod.rs`. Routes in `src/routes/{web,api,channels}.rs`. Jobs, events, listeners, models in `src/{jobs,events,listeners,models}/`.
- Controllers become handlers. Group routes with `middleware(...).group(...)`.
- FormRequest becomes an input struct: `#[laravel::input(fills = Model)]` plus `#[validate(...)]` on fields. The Rust type is the rule: a `String` needs no "string" rule.
- Every input must declare who may submit it, or it fails to compile: `error[E0277]: \`StoreChirp\` doesn't say who may submit it`. Use `#[validate(anyone)]`, `#[validate(authenticated)]`, or `#[validate(authorize(..))]` (policy).
- Invalid input returns 422 JSON before the handler runs, e.g. `{"message":"The message field is required.","errors":{"message":["The message field is required."]}}`. Unknown extra fields (e.g. `id=500`) are ignored.
- Route-model binding: `/chirps/{chirp}` loads the model. A missing id returns 404.
- Typed columns in queries (`Chirp::created_at.desc()`). A misspelled column (`Chirp::create_at`) fails at build with `error[E0599]`, and the compiler suggests `created_at`.
- No `$fillable` or `$guarded`. Typed input makes mass assignment impossible. Create records with `..input`.
- Models: declare every column with a type. Declare relations as typed fields (User has many Campaigns). Declare notification routing (mail, SMS) in the model file. A factory may live in the same file.
- Everything is async. `.await` auth, DB, mail, and HTTP calls.
- Use `Password` (or a similar type) for secrets so it is never serialized into responses.
- Inertia: full support, including deferred props, polling, and `clear_history`. Frontends: React, Vue, Svelte.
- Queued work: `Job(args).dispatch().await`. Use it when work must survive a crash or retry.
- Concurrency: run slow independent calls at once. `task::select` returns the first finished result.
- Cache: `remember`, and "flexible" caching with fluent TTLs such as `10.minutes()`.
- HTTP client: async, with timeout and retry set explicitly.
- Mail: Mailables with built-in Tailwind mail components. Providers: Resend, SES, Cloudflare Mail, or custom.
- Notifications: fan out to mail, SMS, or Slack. Notifications can be queued.
- Signed temporary URLs are built in. Filesystem supports S3 and R2.
- Testing: queue fake, factories, POST requests, assert a job was pushed with given props, assert DB records.

## Performance (Laravel's own numbers, source 3)

Simple app on Laravel Cloud. Bigger apps will differ. Laravel's numbers, not independently measured here.

- Peak req/s: Laravel Rust 1,774; Rocket 1,623; Beego 1,596; Rails 253; Django 183; Laravel PHP 97 (about 18x).
- CPU at steady 50 req/s: Rust 4.2% vs PHP 52.4%.
- Wake from sleep, median: 154 ms vs 712 ms.

## Pitfalls

- Background tasks run in-process between requests. They are NOT a durable queue. Use queued jobs when durability matters.
- Do not port PHP line by line. Rewrite to the Rust API the docs show. Do not expect `$fillable`, magic attributes, or dynamic properties.
- Build cost: cold build on Laravel Cloud median 3m 1s vs 27s for PHP. Incremental dev rebuild about 0.92s on a Mac. Budget CI and deploy time.
- Compiler strictness is the point: fix type errors, do not work around them with `unwrap()` or loose types.

## Sources

1. DCodeMania, earlier Laravel Rust video (low-res frames).
2. DCodeMania, "Laravel Rust First Look: Install, Speed Test and the Catch" (4:37, English captions, clear code frames).
3. Laravel, "Laravel Rust benchmark" blog post, `laravel.com/blog/laravel-rust-benchmark`.
