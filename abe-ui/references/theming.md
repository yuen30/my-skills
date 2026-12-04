Read when changing colors, OKLCH variables, @theme inline, or creating themes.

Docs: https://ui.shadcn.com/docs/theming

## Rules

- Colors are OKLCH CSS variables on `:root` and `.dark`, exposed to Tailwind through `@theme inline`. Components use tokens (`bg-primary text-primary-foreground`).
- Pair every surface token with a `-foreground` token (`background`, `card`, `popover`, `primary`, `secondary`, `muted`, `accent`). Plain: `destructive`, `border`, `input`, `ring`, plus `--radius`.
- Order in `index.css`: `@import "tailwindcss"; @import "tw-animate-css"; @custom-variant dark (&:is(.dark *));`, then `:root`, `.dark`, `@theme inline`, then `@layer base` (`* { @apply border-border outline-ring/50 }`, `body { @apply bg-background text-foreground }`).
- Every token added to `:root` must also be set in `.dark` and mapped in `@theme inline` as `--color-<name>: var(--<name>)`.
- Add a new semantic color (e.g. `success`, `warning`) as the same trio: `--success`, `--success-foreground`, `--color-success*` mapping. Don't use ad hoc `bg-green-500`.
- Radius: set `--radius` once; `--radius-sm/md/lg/xl` derive from it via `calc()` in `@theme inline`.

## Pitfalls

- Use `@theme inline`, not plain `@theme`, for tokens that point at `var(--x)`. Plain `@theme` resolves the var at the wrong scope, so `.dark` overrides (and `data-tone` overrides) do not take effect.
- Do not wrap values in `hsl(...)` (v3 style: `hsl(var(--primary))`). v4 variables hold full `oklch(...)` values.
- `--color-*` tokens in `@theme inline` are what create `bg-*`/`text-*` utilities. A variable in `:root` alone gives no utility.
- Newer shadcn has no `--destructive-foreground`; `text-destructive-foreground` may be undefined. Check the installed `index.css` before using it.
- Keep dark-mode contrast: foreground/background at WCAG AA (4.5:1 text, 3:1 UI). `muted-foreground` on `muted` is the usual failure.
- Never hand-edit tokens in component files; change variables.
