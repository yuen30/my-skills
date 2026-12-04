Read when composer.json requires filament/filament (or any filament/* package).

# Filament

Filament's API differs sharply between major versions (v3 vs v4+). Never write from memory; use the docs bundled with the locked packages.

## Workflow

1. Find the nearest `composer.json`/`composer.lock`; read locked `filament/*` versions (`composer show --locked 'filament/*'`).
2. Resolve the real vendor dir (`composer config vendor-dir --absolute`); do not assume `vendor/`.
3. Search bundled docs: `rg --files "<vendor-dir>/filament" -g '*.md' | rg '/docs/'`, then `rg -n -i "<feature>" "<vendor-dir>/filament" -g '*.md'`. Docs live per package (`actions/`, `forms/`, `infolists/`, `notifications/`, `schemas/`, `tables/`, `widgets/`); layout is version-dependent, so discover it.
4. Read the smallest relevant docs, including linked upgrade/prerequisite docs, before writing code.
5. Inspect existing resources, pages, relation managers, schemas, policies, tests and follow their conventions.
6. Implement outside `vendor/`; never edit vendor files or copy bundled docs into the app or this skill.

## Evidence order

1. Bundled docs of the locked version.
2. Installed package source, when docs are ambiguous.
3. Official docs for the exact installed major/minor, only if local docs are missing.
4. Blog posts, snippets, answers for other versions are unverified; heed deprecation/upgrade notices before reusing old project patterns.
