Read when wiring dark mode or next-themes.

Docs: https://ui.shadcn.com/docs/dark-mode

## Rules

- Both halves are required: Tailwind `@custom-variant dark (&:is(.dark *));` in CSS, and a provider that toggles the `dark` class on `<html>` (`next-themes` with `attribute="class"`). Missing either one is the usual "dark mode not working".
- Use `defaultTheme="system"` with `enableSystem`.
- Next.js: put `suppressHydrationWarning` on `<html>` and mount `ThemeProvider` in the root layout; otherwise hydration warnings and flash of wrong theme.
- Never read the theme during SSR/first render to pick UI (icons, labels). `useTheme()` is `undefined` until mounted; guard with a mounted check or CSS (`dark:hidden`).
- Style through tokens (`bg-background`), so `.dark` variables do the work. Avoid per-component `dark:bg-neutral-900` overrides.
- Every token set in `:root` needs a `.dark` counterpart (see theming.md), and check contrast in both.
- daisyUI projects do not use this; they use `data-theme` (see daisyui.md).
