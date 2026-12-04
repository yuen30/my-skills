---
name: abe-ui
description: "Tailwind CSS v4 UI with shadcn/ui or daisyUI: setup, components, theming, dark mode, visual design/aesthetics. Use for components.json, components/ui/, @radix-ui, daisyui, Tailwind v4 @theme, or building, styling or art-directing UI."
---

# abe-ui

UI work on Tailwind CSS v4 (CSS-first config) with either shadcn/ui or daisyUI. Detect the kit first, then read only the references you need.

## Step 1 — Detect the UI kit

```shell
test -f components.json && cat components.json
grep '"@radix-ui' package.json; ls components/ui 2>/dev/null
grep '"daisyui"' package.json; grep -r '@plugin "daisyui"' --include='*.css' .
```

| Signal | Kit | Read |
|--------|-----|------|
| `components.json`, `@radix-ui/*` dependency, or `components/ui/` folder | shadcn/ui | shadcn references below |
| `daisyui` in package.json or `@plugin "daisyui"` in CSS | daisyUI | [references/daisyui.md](references/daisyui.md) |
| Neither (greenfield) | undecided | No kit detected (greenfield): ask the user which kit (shadcn/ui or daisyUI) before writing any UI code. Do not pick a default yourself |

Never mix daisyUI classes into a shadcn/ui project or the reverse. They are alternatives: semantic classes (`btn`, `card`) vs owned source in `components/ui/` styled with utilities. If heavy daisyUI overrides are needed everywhere, raise shadcn/ui as a decision point instead of layering both.

## Shared Rules (both kits)

- Use theme tokens (`bg-background`, `text-foreground` in shadcn; `bg-base-100`, `text-base-content` in daisyUI), never hex or raw palette colors. Colors are OKLCH. Theme and dark mode depend on this.
- Compose the kit's component, don't fork or hand-roll markup. shadcn: edit `components/ui/` directly; use `cn()` (clsx + twMerge) for conditional classes.
- Accessibility is not automatic: check roles, `aria-*`, focus and keyboard behavior on interactive parts.
- Confirm installed versions (`npm ls tailwindcss daisyui`) before using version-specific syntax.

## Where to Read More

| Topic | Reference | Read when |
|-------|-----------|-----------|
| Tailwind v4 | [references/tailwind-v4.md](references/tailwind-v4.md) | Configuring `@theme`, the Vite plugin, or migrating v3 to v4 (either kit) |
| daisyUI | [references/daisyui.md](references/daisyui.md) | Project uses daisyUI: install, classes, `data-theme` themes |
| shadcn theming | [references/theming.md](references/theming.md) | Changing colors, OKLCH variables, `@theme inline`, creating themes |
| shadcn dark mode | [references/dark-mode.md](references/dark-mode.md) | Wiring dark mode / next-themes |
| aesthetics | [references/aesthetics.md](references/aesthetics.md) | Designing a distinctive look: art direction, typography, color, motion pitfalls, checklist |
