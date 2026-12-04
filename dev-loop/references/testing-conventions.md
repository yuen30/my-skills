Read when writing or reviewing tests for business features (documents, money, permissions, APIs).

# Testing conventions (user rules)

1. **Must-have tests** for any feature that touches them:
   - Document numbers: concurrent requests never produce duplicate or skipped-by-error numbers.
   - Status flow: DRAFT to POSTED to VOID; POSTED/VOID cannot be edited; a stale `version` returns 409.
   - Permissions: a user of company A cannot read or change company B's data; missing permission returns 403.
   - Idempotency: the same `Idempotency-Key` twice creates one record and returns the same response.
   - Money: VAT rounding, decimal totals and amount-in-words edge cases.
2. **Real database:** repository and integration tests run against the same DB engine as production (container in CI), not mocks or SQLite stand-ins. Build data with factories/seeders, not hand-written SQL.
3. **Every bug fix** adds a regression test that fails before the fix.
4. Tests run in CI on every PR; a red pipeline blocks the merge.
