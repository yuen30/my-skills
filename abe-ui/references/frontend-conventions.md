Read when building screens, forms, tables or document pages in a web frontend (React/Next.js, Vue, Blade/Livewire, Django templates) or Flutter. Pairs with abe-framework backend-conventions.md.

# Frontend conventions (user rules)

1. **One API client:** a single typed client (generated from OpenAPI when available) adds auth and `X-Request-Id`, and turns `application/problem+json` errors into one error type handled in one place. No scattered `fetch`/`axios` calls.
2. **Forms:** schema validation (e.g. zod + react-hook-form; Flutter `Form` validators). Map backend 422 `errors` to their fields, focus/scroll to the first error. Submit once: disable the button while pending and send an `Idempotency-Key`. Warn before leaving with unsaved changes.
3. **Data tables:** server-side pagination, filter and sort using the backend's whitelisted fields. Web: keep filters/page/sort in the URL query so links are shareable and Back works. Exports run as backend jobs, not client-side.
4. **Four states on every screen:** loading (skeleton), empty, error (with retry), no permission. Never a blank screen.
5. **Thai formatting:** dates `dd/MM/yyyy`; ask whether to show ค.ศ. or พ.ศ. Numbers via `Intl.NumberFormat('th-TH')` (Flutter `intl` `th`), money `฿` with 2 decimals. Never do money math with floats in the UI; display the backend's decimal strings.
6. **Document pages:** status badge colors from tokens; POSTED/VOID render read-only; on 409 (`version` mismatch) show "modified by someone else" with a reload action, never silently overwrite; a history tab reads `audit_logs`.
7. **Permission-aware UI:** hide or disable actions using permissions from `/me`; the backend still enforces every permission.
8. **Fast data entry:** line-item grids support Tab/Enter to move between cells and add a row, a keyboard shortcut to save (e.g. Ctrl/Cmd+S), and a visible focus ring.
