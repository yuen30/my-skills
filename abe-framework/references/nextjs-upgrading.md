Read when bumping a Next.js major version, running codemods, or fixing upgrade breakage.

# Next.js upgrading

## Execute

1. Upgrade deps with the repo's package manager (Next and React together).
2. Run official codemods for the exact source/target (`npx @next/codemod@latest ...`); inspect diffs; never mix with unrelated refactors.
3. Fix compiler/type errors in bounded groups; change config/CI/containers/adapters only where required. Temporary shims get a documented removal condition.

## Commonly missed breakages (verify against the bundled migration guide)

- Next 15: `params`, `searchParams`, `cookies()`, `headers()`, `draftMode()` are async (must `await`); fetch/GET Route Handler caching defaults changed to uncached.
- Next 16: `middleware` convention renamed to `proxy`; check removed/renamed config and experimental flags.
- Peer-dependency warnings on React or auth/UI libraries are not harmless; check the library's support for the new React.
