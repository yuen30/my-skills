---
name: abe-ui
description: "Pick the UI kit (shadcn/ui vs daisyUI) on Tailwind CSS v4; daisyUI setup and themes, Tailwind v4 @theme and v3 migration, visual design/aesthetics. Use for kit detection, daisyui, Tailwind v4 @theme, or art-directing UI. shadcn/ui-specific work (CLI, components.json, theming, components) belongs to the `shadcn` skill."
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
| `components.json`, `@radix-ui/*` dependency, or `components/ui/` folder | shadcn/ui | load the `shadcn` skill |
| `daisyui` in package.json or `@plugin "daisyui"` in CSS | daisyUI | [references/daisyui.md](references/daisyui.md) |
| Neither (greenfield) | undecided | No kit detected (greenfield): ask the user which kit (shadcn/ui or daisyUI) before writing any UI code. Do not pick a default yourself |

Never mix daisyUI classes into a shadcn/ui project or the reverse. They are alternatives: semantic classes (`btn`, `card`) vs owned source in `components/ui/` styled with utilities. If heavy daisyUI overrides are needed everywhere, raise shadcn/ui as a decision point instead of layering both.

## Shared Rules (both kits)

- Ask-first answers: before asking the user a project-level question, read `.agents/memory/DECISIONS.md` (project-memory); use a recorded answer, else ask and record it.
- Screens, forms, tables and document pages follow [frontend-conventions.md](references/frontend-conventions.md) (user rules): one typed API client, schema forms with backend field errors and Idempotency-Key, server-side tables with URL state, four screen states, Thai formatting, read-only POSTED/VOID and 409 handling, permission-aware UI, keyboard data entry.
- Use theme tokens (`bg-background`, `text-foreground` in shadcn; `bg-base-100`, `text-base-content` in daisyUI), never hex or raw palette colors. Colors are OKLCH. Theme and dark mode depend on this.
- Brand colors: before choosing or applying colors, ask the user which company the work is for (TOA or Captain) and wait for the answer; then use that company's palette from [references/aesthetics.md](references/aesthetics.md). Never infer the company or pick a default.
- Compose the kit's component, don't fork or hand-roll markup.
- Accessibility is not automatic: check roles, `aria-*`, focus and keyboard behavior on interactive parts.
- Confirm installed versions (`npm ls tailwindcss daisyui`) before using version-specific syntax.

## Where to Read More

| Topic | Reference | Read when |
|-------|-----------|-----------|
| Frontend conventions | [references/frontend-conventions.md](references/frontend-conventions.md) | Any screen, form, data table or document page (web or Flutter) |
| Tailwind v4 | [references/tailwind-v4.md](references/tailwind-v4.md) | Configuring `@theme`, the Vite plugin, or migrating v3 to v4 (either kit) |
| daisyUI | [references/daisyui.md](references/daisyui.md) | Project uses daisyUI: install, classes, `data-theme` themes |
| aesthetics | [references/aesthetics.md](references/aesthetics.md) | Designing a distinctive look: art direction, typography, color, motion pitfalls, checklist |

## shadcn/ui

shadcn/ui work: load the `shadcn` skill. Pitfalls it does not cover:

- Use `@theme inline`, not plain `@theme`, for tokens that point at `var(--x)`; otherwise `.dark` overrides do not apply.
- No `hsl(var(--x))` (v3 style). v4 variables hold full `oklch(...)` values.
- `text-destructive-foreground` may be undefined in newer versions. Check the installed CSS first.
- Dark mode needs both halves: `@custom-variant dark (&:is(.dark *));` in CSS and a provider (`next-themes`, `attribute="class"`) toggling `.dark` on `<html>`.
- Next.js: `suppressHydrationWarning` on `<html>`. `useTheme()` is `undefined` until mounted: guard with a mounted check or `dark:hidden`.
- Check `muted-foreground` on `muted` contrast in both themes (WCAG AA 4.5:1).
