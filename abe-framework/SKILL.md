---
name: abe-framework
description: "Framework skill for Next.js, Astro, Angular, React (Vite SPA), React Three Fiber, Go Fiber v3, Hono, Laravel, Filament, Django/DRF, Odoo and Frappe/ERPNext. Use when adding endpoints, handlers, routes, pages or components, or writing, reviewing, upgrading or debugging code in these frameworks (next.config, angular.json, astro.config, go.mod with gofiber, artisan, manage.py, __manifest__.py, hooks.py)."
---

# ABE Framework

One skill for every supported framework. Detect the stack, then read ONLY the matching reference(s); do not load references for frameworks the project does not use.

## Step 1: Detect the stack

| Marker in the project | Read |
|---|---|
| `next.config.*` or `"next"` dependency | the `nextjs-*.md` file for the task (routing below) |
| `astro.config.*` / `.astro` files | [astro.md](references/astro.md) |
| `go.mod` requiring `github.com/gofiber/fiber` | [go-fiber.md](references/go-fiber.md) |
| `artisan` / `laravel/framework` in composer.json | [laravel.md](references/laravel.md) |
| `filament/filament` (or any `filament/*`) in composer.json | [filament.md](references/filament.md) (plus laravel.md for non-Filament Laravel code) |

Other frameworks (Angular, React/Vite, React Three Fiber, Hono, Django, Odoo, Frappe): no reference; apply the shared rules below and fetch version-matched official docs.

Monorepos: detect per app/package from the file being changed, not from the repo root.

## Shared rules (apply to every framework)

- Backend APIs, jobs and integrations follow [backend-conventions.md](references/backend-conventions.md) (user rules): problem+json errors, idempotency keys, RBAC per company, boundary validation to DTOs, paginated whitelisted lists, request_id logging, queued idempotent jobs, `/api/v1` + `/health`/`/ready`, rate limits.
- Printable documents, PDFs, exports and large reports follow [documents-reports.md](references/documents-reports.md); secrets, tokens, uploads, PII and dependency audits follow [security-conventions.md](references/security-conventions.md) (user rules).
- Detect the installed version first (lockfile / resolved package, not just the constraint) and state it before giving version-specific guidance. If detection is impossible, say so instead of guessing.
- Training-data knowledge of these frameworks may be stale. Prefer docs bundled with the installed package (e.g. `node_modules/next/dist/docs/`, `<vendor-dir>/filament/*/docs/`), then version-matched official docs (Context7 if available), over memory. If bundled docs are missing, say so.
- Do not invent APIs, classes, config keys or hook signatures; verify against the docs for the detected version.
- Don't mix legacy and new patterns of a major version. Follow the patterns of the installed version and the project's existing conventions; don't force a migration that was not asked for.
- Run the repository-defined checks (typecheck, lint, tests, build) and report anything unverified.

## Reference routing

| File | Read when |
|---|---|
| [backend-conventions.md](references/backend-conventions.md) | Any backend API, job or integration work, every stack |
| [documents-reports.md](references/documents-reports.md) | Tax invoice/receipt PDFs, amount in Thai words, original/copy prints, Excel exports, large reports |
| [security-conventions.md](references/security-conventions.md) | Secrets, tokens/sessions, file uploads, PII masking, dependency audit |
| [nextjs-ai-agents.md](references/nextjs-ai-agents.md) | Project has a `nextjs-agent-rules` block (never edit inside markers) |
| [nextjs-data-security.md](references/nextjs-data-security.md) | Authn/authz, Server Actions, Route Handlers, env vars, caching, CSP, data exposure; pre-ship Verified/Not verified labels |
| [nextjs-pages-router.md](references/nextjs-pages-router.md) | App uses `pages/`, getServerSideProps, API Routes, `_app`/`_document`, or router migration |
| [nextjs-upgrading.md](references/nextjs-upgrading.md) | Next.js/React major bump, codemods, upgrade breakage |
| [astro.md](references/astro.md) | Any Astro work (iron laws, anti-patterns, quick reference) |
| [go-fiber.md](references/go-fiber.md) | Go Fiber v3 code or v2 to v3 migration |
| [laravel.md](references/laravel.md) | Laravel apps, artisan, upgrades, old vs new conventions |
| [filament.md](references/filament.md) | Filament resources, panels, forms, tables, widgets |
