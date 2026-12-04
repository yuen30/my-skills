Read when changing colors, OKLCH variables, @theme inline, or creating themes.

Docs: https://ui.shadcn.com/docs/theming

## Rules

- Colors are OKLCH CSS variables on `:root` and `.dark`, exposed to Tailwind through `@theme inline`. Components use tokens (`bg-primary text-primary-foreground`), never hex or raw palette colors.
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

## Color Tone Recipes

Tones are brand layers over the neutral shadcn base. Keep OKLCH, override only the variables below, never hex in components. Set `<html data-tone="executive">`. Selectors: `:root[data-tone="x"]` (light) and `.dark[data-tone="x"]` (dark); dark overrides are required, not derived.

| Tone | Best for | Direction |
|------|----------|-----------|
| `executive` | SaaS dashboards, admin panels, CRM | Zinc surfaces, cyan focus, restrained contrast |
| `fintech` | Billing, analytics, finance tools | Ink neutrals, emerald primary, mint feedback |
| `studio` | Portfolios, creative tools, media apps | Charcoal base, violet primary, coral accent |
| `commerce` | Product, booking, marketplace UI | Warm neutral base, amber primary, rose accent |

Values are `oklch(L C H)` triplets, in order: primary, primary-foreground, secondary, secondary-foreground, accent, accent-foreground, ring.

- `:root[data-tone="executive"]`: 0.34 0.045 255; 0.985 0 0; 0.96 0.006 255; 0.25 0.035 255; 0.9 0.07 215; 0.23 0.04 255; 0.68 0.13 215
- `.dark[data-tone="executive"]`: 0.78 0.12 215; 0.16 0.025 255; 0.25 0.018 255; 0.96 0.004 255; 0.32 0.07 220; 0.94 0.04 215; 0.74 0.13 215
- `:root[data-tone="fintech"]`: 0.46 0.14 155; 0.985 0 0; 0.96 0.02 160; 0.22 0.05 160; 0.9 0.08 175; 0.2 0.045 165; 0.64 0.15 155
- `.dark[data-tone="fintech"]`: 0.76 0.16 155; 0.16 0.035 160; 0.24 0.035 165; 0.95 0.02 160; 0.32 0.075 175; 0.91 0.06 170; 0.72 0.16 155
- `:root[data-tone="studio"]`: 0.48 0.18 300; 0.985 0 0; 0.96 0.014 300; 0.24 0.055 300; 0.88 0.1 25; 0.23 0.05 25; 0.66 0.17 300
- `.dark[data-tone="studio"]`: 0.74 0.18 300; 0.18 0.045 300; 0.25 0.04 300; 0.95 0.018 300; 0.33 0.1 25; 0.92 0.07 25; 0.72 0.18 300
- `:root[data-tone="commerce"]`: 0.6 0.16 70; 0.18 0.035 70; 0.96 0.025 80; 0.25 0.045 65; 0.9 0.075 20; 0.24 0.055 20; 0.68 0.15 65
- `.dark[data-tone="commerce"]`: 0.78 0.15 70; 0.18 0.035 70; 0.25 0.035 75; 0.95 0.025 80; 0.34 0.09 20; 0.93 0.055 25; 0.76 0.14 65

For data-heavy apps start with `executive` or `fintech`. For public product pages start with `commerce` or `studio`, and keep the rest of the UI neutral so the tone does not dominate every surface.
