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

## Verification

- Negative tests: unauthenticated, unauthorized, cross-tenant, malformed, replayed, oversized.
- Secrets absent from client bundles/generated output; cached responses cannot cross users/tenants.
- Next.js-specific: test the real start/preview path, not only dev; no deprecation warnings; cache lifetime, invalidation and multi-instance behavior match requirements.
- Label each gate in the report: Verified (command/test/artifact/observation), Not verified (missing env/access), Failed (blocks release), Accepted risk (owned, with impact and follow-up). Never declare production-ready with unverified or failed gates.
