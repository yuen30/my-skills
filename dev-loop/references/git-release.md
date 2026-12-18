Read when committing, opening a PR, tagging a release or writing a changelog.

# Git and release (user rules)

1. **Branch:** commit to the current branch; create a new branch only when the user asks.
2. **Commits:** Conventional Commits `type(scope): summary` (`feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `ci`), no emoji or Gitmoji prefix. One logical change per commit; never commit secrets. When a GitHub issue exists for the work, add a `Refs #N` line in the commit body.
3. **PR template:** what changed, why, how it was tested, risk and rollback, screenshots for UI.
4. **Releases:** semver tags `vX.Y.Z` trigger the production deploy; `CHANGELOG.md` is generated from the commits since the last tag.
5. Never force-push or rewrite history of a shared branch.
