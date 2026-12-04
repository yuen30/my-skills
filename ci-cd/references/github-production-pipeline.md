Read when a GitHub Actions pipeline needs selective builds (change detection) or dependency-gated jobs with skippable matrix builds.

## Production pipeline gotchas

### Detect changes: all-zero `before` SHA

On first push or branch creation, `github.event.before` is `0000000000000000000000000000000000000000` (or empty); `git diff` against it fails. Fall back to the full tree, and also when the diff itself fails. Also build when the image is missing in ECR (first deploy). Checkout needs `fetch-depth: 0` for the diff.

```bash
BEFORE="${{ github.event.before }}"
if [ -z "${BEFORE}" ] || [ "${BEFORE}" = "0000000000000000000000000000000000000000" ]; then
  CHANGED="$(git ls-tree -r --name-only HEAD)"
else
  CHANGED="$(git diff --name-only "${BEFORE}" "${{ github.sha }}" || git ls-tree -r --name-only HEAD)"
fi
```

### Treat "skipped" as success

When a matrix build is skipped for unchanged services, downstream jobs must not read that as failure. `always()` plus an explicit result check lets the job run:

```yaml
  deploy:
    needs: [build, detect-services]
    if: >
      always() &&
      needs.detect-services.result == 'success' &&
      (needs.build.result == 'success' || needs.build.result == 'skipped')
```

Without `always()`, a skipped dependency skips the deploy too. A real `failure` of `build` still blocks it.
