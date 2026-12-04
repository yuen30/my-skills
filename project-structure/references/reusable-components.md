Read when creating or reviewing UI components (React/Next.js, Vue, Blade/Livewire, Flutter widgets) or when a screen repeats markup from another screen.

# Reusable components (user rules)

## Three tiers

| Tier | Folder (web; Flutter: `lib/shared/widgets/`, `lib/features/<x>/widgets/`) | Holds |
|---|---|---|
| 1. Kit | `components/ui/` | shadcn/daisyUI primitives; do not edit for one screen |
| 2. Shared business | `components/shared/` | Components every business screen uses (list below) |
| 3. Feature | `features/<x>/components/` | Used by one feature only |

Imports point down only: feature uses shared and kit; shared uses kit; kit uses neither.

## Standard shared set (build once, reuse on every ERP screen)

`MoneyInput` / `MoneyText` (decimal string, ฿, 2 decimals), `ThaiDateInput` / `DateText` (dd/MM/yyyy, era from DECISIONS.md), `StatusBadge` (colors from tokens), `DataTable` (server pagination/sort/filter, URL state), `DocumentLayout` (header, number, status, actions, history tab), `PermissionGate` (hide/disable by `/me` permissions), `AsyncState` (loading/empty/error/no-permission), `FormField` (label, error, required mark). These implement abe-ui frontend-conventions.md; create them only when the project lacks an equivalent.

## Rules

- Shared components take data through props and emit events/callbacks; they never fetch data or read global stores. The page or a feature hook fetches.
- Variants through props or `cva`, never a copied component with small changes (`ButtonBlue`, `TableForReceipt`).
- Promote a feature component to `shared/` on its second real user, not in advance.
- Compose with `children`/slots instead of adding a boolean prop for every case; more than ~5 boolean props means split it.
- One component per file; file name = component name. Keep within the ~200-line limit (oop-clean-code.md).
- A new screen should mostly assemble shared components; if it needs lots of new markup, check whether a shared component is missing.
