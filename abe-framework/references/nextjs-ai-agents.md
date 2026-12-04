Read when creating, inspecting, debugging, or reviewing a Next.js project as an agent, before code changes.

# Next.js: agent workflow

Do not guess a Next.js API from memory; the installed version ships its own docs.

1. Start from the file/app being changed, not the repo root. Find the nearest package root; inspect `package.json`, lockfile, scripts, and installed `next/package.json`.
2. Read `node_modules/next/dist/docs/` from that package root (monorepo: may be hoisted or absent at the workspace root). Search filenames/headings first; read only the guides for the task (routing, rendering, data, caching, security, deployment, migration).
3. Follow deprecation/migration notices in those guides. Prefer local runtime behavior and tests over examples from another version.
4. Inspect existing conventions and tests, implement, run the project's narrow checks, then build/typecheck/lint/tests.
5. If the package or bundled docs are unavailable, inspect the package manager/workspace layout first; official docs matching the installed version are the fallback only.

## New project bootstrap

- Respect the requested package manager, runtime, deploy target, repo rules; do not impose a stack.
- Read the scaffolder's help and generated files instead of copying flags/versions from memory.
- Add auth, DB, i18n, UI, testing, Docker only when required. Then switch to the bundled-doc workflow and set boundaries via `project-structure`.

## Generated agent rules

`next dev` may write a managed `<!-- BEGIN:nextjs-agent-rules --> ... <!-- END:nextjs-agent-rules -->` block. Never edit inside the markers; put project rules outside. The generator is in the installed package (typically `next/dist/server/lib/generate-agent-files.js`).

## Done when

Matches installed version; no deprecated behavior introduced; managed block intact; repo-defined verification run; unverified assumptions reported.
