Read when the app uses pages/, getServerSideProps, API Routes, _app/_document, or is migrating incrementally to App Router.

# Next.js Pages Router

Applies only if the app has `pages/`, `src/pages/`, API Routes, `_app`/`_document`/`_error`, or Pages data-fetching functions. Do not apply to App Router-only apps. Do not migrate routers unless the user explicitly asks.

## Incremental migration

1. Define the route/feature boundary; read both router migration guides from the installed package.
2. Map old rendering, data, error, metadata, auth, cache semantics to acceptance tests.
3. Move one coherent route group at a time; keep Domain/Application code router-independent.
4. Never import App Router-only APIs (`next/navigation` server APIs, `next/headers`) into remaining Pages code; `next/router` vs `next/navigation` differ.
5. Verify cross-router navigation, rewrites, cookies, sessions, assets, deploy output. Delete legacy files only when nothing depends on them.
6. A route cannot exist in both routers at the same path.
