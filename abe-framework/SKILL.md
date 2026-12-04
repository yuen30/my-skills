---
name: abe-framework
description: "Framework skill for Next.js, Astro, Angular, React (Vite SPA), React Three Fiber, Go Fiber v3, Hono, Laravel, Filament, Django/DRF, Odoo and Frappe/ERPNext. Use when adding endpoints, handlers, routes, pages or components, or writing, reviewing, upgrading or debugging code in these frameworks (next.config, angular.json, astro.config, go.mod with gofiber, artisan, manage.py, __manifest__.py, hooks.py)."
---

# ABE Framework

One skill for every supported framework. Detect the stack, then read ONLY the matching reference(s); do not load references for frameworks the project does not use.

## Step 1: Detect the stack

| Marker in the project | Read |
|---|---|
| `next.config.*` or `"next"` dependency | [nextjs.md](references/nextjs.md), plus the `nextjs-*.md` file for the task |
| `astro.config.*` / `.astro` files | [astro.md](references/astro.md) |
| `go.mod` requiring `github.com/gofiber/fiber` | [go-fiber.md](references/go-fiber.md) |
| `artisan` / `laravel/framework` in composer.json | [laravel.md](references/laravel.md) |
| `filament/filament` (or any `filament/*`) in composer.json | [filament.md](references/filament.md) (plus laravel.md for non-Filament Laravel code) |

Other frameworks (Angular, React/Vite, React Three Fiber, Hono, Django, Odoo, Frappe): no reference; apply the shared rules below and fetch version-matched official docs.

Monorepos: detect per app/package from the file being changed, not from the repo root.

## Shared rules (apply to every framework)

- Detect the installed version first (lockfile / resolved package, not just the constraint) and state it before giving version-specific guidance. If detection is impossible, say so instead of guessing.
- Training-data knowledge of these frameworks may be stale. Prefer docs bundled with the installed package (e.g. `node_modules/next/dist/docs/`, `<vendor-dir>/filament/*/docs/`), then version-matched official docs (Context7 if available), over memory. If bundled docs are missing, say so.
- Do not invent APIs, classes, config keys or hook signatures; verify against the docs for the detected version.
- Don't mix legacy and new patterns of a major version. Follow the patterns of the installed version and the project's existing conventions; don't force a migration that was not asked for.
- Run the repository-defined checks (typecheck, lint, tests, build) and report anything unverified.

## Sibling skills

- `project-structure` — where files and folders go (layout, layering) for every stack.
- `abe-ui` — UI kit work: Tailwind v4, shadcn/ui, daisyUI.
- `web-research` — current facts, release notes, error fixes from the web.
- `abe-data` — Prisma, Drizzle, Eloquent, SQLAlchemy for schema, migrations and queries.

## Reference routing

| File | Read when |
|---|---|
| [nextjs.md](references/nextjs.md) | Any Next.js work (entry point, shared Next.js rules) |
| [nextjs-ai-agents.md](references/nextjs-ai-agents.md) | Before code changes; creating, inspecting, debugging or reviewing a Next.js project; `nextjs-agent-rules` block |
| [nextjs-data-security.md](references/nextjs-data-security.md) | Authn/authz, Server Actions, Route Handlers, env vars, caching, CSP, data exposure |
| [nextjs-pages-router.md](references/nextjs-pages-router.md) | App uses `pages/`, getServerSideProps, API Routes, `_app`/`_document`, or router migration |
| [nextjs-production-checklist.md](references/nextjs-production-checklist.md) | Preparing a Next.js app to ship |
| [nextjs-upgrading.md](references/nextjs-upgrading.md) | Next.js/React major bump, codemods, upgrade breakage |
| [astro.md](references/astro.md) | Any Astro work (iron laws, anti-patterns, quick reference) |
| [go-fiber.md](references/go-fiber.md) | Go Fiber v3 code or v2 to v3 migration |
| [laravel.md](references/laravel.md) | Laravel apps, artisan, upgrades, old vs new conventions |
| [filament.md](references/filament.md) | Filament resources, panels, forms, tables, widgets |
