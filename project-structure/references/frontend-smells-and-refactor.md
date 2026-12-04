Read when reviewing React/Next.js code for layering smells, or splitting a fat component (soft threshold ~150-200 lines) into helpers/hooks/lib/types.

# Frontend Smells and Refactor Recipe

## Smells → fix

| # | Smell | Fix |
|---|---|---|
| 8 | API-shape mapping or business rule (`isEditable` from status) inline in a component | Move to `lib/` (e.g. `lib/normalizers/order.ts`), not `helpers/` — it carries domain meaning; never scatter the same rule across components |

## Refactor recipe: breaking apart a fat component

Extract in this order:

1. **Pure calculations → `helpers/`.** Anything not depending on React, the DOM, or state (e.g. `calculateDiscountedTotal(total, pct)`, `formatCurrency`).
2. **State and effects → `hooks/`.** Move `useState`/`useEffect` orchestration into `useX()` returning `{ data, isLoading, error }`.
3. **API logic → `lib/`.** Move `fetch()` and response normalization (snake_case → domain shape) into `lib/api/<resource>.ts`; the hook calls it.
4. **Shared types → `types/`.** Any type used in 2+ files moves to `types/<domain>.ts`.
5. **What remains is props in, JSX out.**

Result: helpers are unit-testable without rendering, the hook is testable with fake adapters, the API function is testable via mock/real adapter swap, and the component is a thin composition layer.
