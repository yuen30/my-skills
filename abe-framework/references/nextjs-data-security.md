Read when implementing or auditing Next.js security (authn/authz, Server Actions, Route Handlers, env vars, caching, CSP).

# Next.js data security

Workflow: resolve installed `next`; read its bundled guides (auth, data security, Server Actions, Route Handlers, env vars, caching, proxy, CSP); map every entry point and trust boundary; trace sensitive data from request to storage, cache, logs, client output; report findings with file evidence, impact, exploit path, smallest fix.

## Required invariants

- Authenticate identity and authorize the resource/action separately.
- Re-authorize every mutation inside its Server Action, Route Handler, or use case. Server Actions are public HTTP endpoints; hiding the button is not protection.
- Authorization lives in the use case or data-access boundary, not only in layouts, Proxy/middleware, or hidden UI.
- Treat params, search params, headers, cookies, form data, JSON bodies as untrusted. Validate shape, size, allowed values, ownership before side effects.
- Return minimal DTOs; never pass raw ORM records or vendor responses to Client Components.
- Secrets and privileged clients are server-only; never in browser-exposed env vars (`NEXT_PUBLIC_*` is inlined into the bundle).
- Isolate user-specific cached data by identity/authorization context, or do not cache it.
- Rate limit and make idempotent expensive or repeatable mutations.

## Boundary inventory (audit at least)

Server Actions/form actions; Route Handlers and legacy API Routes; dynamic/search params; auth callbacks and session refresh; redirects, rewrites, Proxy/middleware; uploads, downloads, webhooks, third-party callbacks; env var reads; server-to-client props and serialized errors; caches, revalidation, logs, analytics, traces.

## Defense in depth

- `server-only` import guards where supported; CSP suited to the deployment/rendering model.
- Tainting and built-in action protections are extra controls, not substitutes for validation and authorization.
- Prefer public identifiers or scoped lookups over exposing internal IDs.
- Map errors to stable public responses; no stack traces, queries, tokens, private records.

## Verification

- Negative tests: unauthenticated, unauthorized, cross-tenant, malformed, replayed, oversized.
- Secrets absent from client bundles/generated output; cached responses cannot cross users/tenants.
- Run repo typecheck, tests, lint, build.

## Report

Order by severity: location, violated invariant, realistic impact, evidence, remediation. Separate confirmed vulnerabilities from hardening suggestions.
