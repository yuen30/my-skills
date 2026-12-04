Read when preparing a Next.js app to ship (pre-release verification).

# Next.js production review

Verification workflow, not an API checklist.

## Target

Identify app package, installed Next.js, router, runtime, package manager, deploy topology. Inspect scripts, CI, env schema, container/platform config, rollback path. Define critical journeys and acceptance criteria. Record what is verifiable locally, in CI, or only post-deploy.

## Gates

- Correctness: repo-defined format, lint, typecheck, unit/integration/E2E, production build; test the real start/preview path; loading, empty, error, not-found, unauthorized states; route/Server Action/Route Handler/cache behavior against bundled docs; no deprecation warnings.
- Security: apply `nextjs-data-security.md` to public and privileged boundaries; secrets server-side and required env vars fail fast; authn, resource authz, validation, rate limits, headers, CSP, error redaction; no user/tenant data leaking via cache or logs.
- Performance/caching: measure before optimizing; inspect client boundaries, dependency weight, waterfalls, image/font/script behavior, render mode; cache lifetime, invalidation, personalization, multi-instance behavior match requirements; cold start and degraded upstream.
- Product: keyboard, focus, labels, contrast, reduced motion, responsive; metadata, canonical, robots, sitemap, social previews; analytics/consent do not expose sensitive data; locale routing/formatting per locale.
- Operations: health/readiness, structured logs, traces, metrics, alert ownership; deploy order, migrations, backward compatibility, rollback, immutable artifacts; volumes, permissions, proxies, CDN, streaming, graceful shutdown; CI installs from lockfile.

## Report

Mark each gate: Verified (command/test/artifact/observation), Not verified (missing env/access), Failed (blocks release), Accepted risk (owned, with impact and follow-up). Never declare production-ready with missing checks or failures hidden behind assumptions.
