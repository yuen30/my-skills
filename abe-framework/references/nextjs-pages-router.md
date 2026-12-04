Read when the app uses pages/, getServerSideProps, API Routes, _app/_document, or is migrating incrementally to App Router.

# Next.js Pages Router

Applies only if the app has `pages/`, `src/pages/`, API Routes, `_app`/`_document`/`_error`, or Pages data-fetching functions. Do not apply to App Router-only apps. Do not migrate routers unless the user explicitly asks.

## Maintenance rules

- Inventory before editing: routes/dynamic segments, special files, API Routes (auth/validation), data flows (SSR/SSG/ISR/client), router hooks/redirects/locales/middleware, providers/global styles, runtime/cache/revalidation.
- Preserve URL, query, status, cache, redirect, and rendering semantics.
- Thin pages; business rules in framework-independent use cases. Validate and authorize API Route input at the boundary.
- Return minimal serializable props; no persistence records (and `getServerSideProps` props are visible in page HTML).
- Add regression tests before refactoring legacy behavior. Follow the installed docs for the data-fetching lifecycle.

## Incremental migration

1. Define the route/feature boundary; read both router migration guides from the installed package.
2. Map old rendering, data, error, metadata, auth, cache semantics to acceptance tests.
3. Move one coherent route group at a time; keep Domain/Application code router-independent.
4. Never import App Router-only APIs (`next/navigation` server APIs, `next/headers`) into remaining Pages code; `next/router` vs `next/navigation` differ.
5. Verify cross-router navigation, rewrites, cookies, sessions, assets, deploy output. Delete legacy files only when nothing depends on them.
6. A route cannot exist in both routers at the same path.

## Verify and hand over

Direct load, client navigation, refresh, error, auth, not-found paths; repo typecheck/lint/tests/prod build; hybrid apps tested in a production-like runtime. State whether result is Pages, hybrid, or migrated; list preserved semantics, changed URLs/contracts, evidence, remaining legacy boundaries.
