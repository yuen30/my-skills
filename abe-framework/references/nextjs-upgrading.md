Read when bumping a Next.js major version, running codemods, or fixing upgrade breakage.

# Next.js upgrading

## Prepare

- Clean or understood working tree; find every Next app in the workspace and its package manager.
- Record versions: Next, React, React DOM, TypeScript, lint tooling, adapters, major integrations. Inventory App/Pages/hybrid routes, custom server, runtime targets, experimental flags, deprecated APIs.
- Read migration guides in each installed `node_modules/next/dist/docs/` and the official upgrade guide for the target; verify the target's requirements (Node, React, TS) first.

## Execute

1. Upgrade deps with the repo's package manager (Next and React together).
2. Run official codemods for the exact source/target (`npx @next/codemod@latest ...`); inspect diffs; never mix with unrelated refactors.
3. Fix compiler/type errors in bounded groups; change config/CI/containers/adapters only where required. Temporary shims get a documented removal condition.
4. Run dev and check whether the managed `nextjs-agent-rules` block was refreshed; keep it intact and commit generated changes with the upgrade.

## Commonly missed breakages (verify against the bundled migration guide)

- Next 15: `params`, `searchParams`, `cookies()`, `headers()`, `draftMode()` are async (must `await`); fetch/GET Route Handler caching defaults changed to uncached.
- Next 16: `middleware` convention renamed to `proxy`; check removed/renamed config and experimental flags.
- Peer-dependency warnings on React or auth/UI libraries are not harmless; check the library's support for the new React.

## Verification order

Install from lockfile; focused tests; typecheck and lint; full tests; production build and start; critical E2E; deploy smoke and observability. Compare routing, rendering, caching, auth, mutations, errors, assets before/after.

## Risk controls

Separate upgrade commits from product refactors. No canary/experimental features in production without scope and rollback. Review lockfile and transitive changes. Stop and reproduce when docs conflict with observed behavior.

## Handover

Source/target versions, guides used, codemods, manual changes, evidence, remaining deprecations, rollback path, risks.
