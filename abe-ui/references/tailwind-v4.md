Read when configuring Tailwind CSS v4 (CSS-first config, @theme tokens), replacing tailwind.config.js, or migrating from v3.

Docs: https://tailwindcss.com/docs (upgrade guide: https://tailwindcss.com/docs/upgrade-guide).

## Rules

- CSS-first. No `tailwind.config.js`, no `content` paths (auto-detected). Tokens live in `@theme` in the main CSS file.
- Entry is `@import "tailwindcss";`. Never `@tailwind base/components/utilities`.
- Vite: use `@tailwindcss/vite` plugin, not PostCSS. No `autoprefixer`/`postcss-import` needed.
- Colors in OKLCH. Never hardcode hex in components; use tokens.
- Dark mode via class: add `@custom-variant dark (&:is(.dark *));`. Default v4 `dark:` follows `prefers-color-scheme` only.
- shadcn `components.json`: `tailwind.config` must be `""` on v4.
- `@theme` defines tokens that generate utilities. Plain `:root` vars do not. Use `@theme inline` when a token references another var (see theming.md).
- Prefer utilities in markup; `@apply` sparingly. Custom utilities use `@utility name { ... }`, not `@layer utilities`.
- Browser floor: Safari 16.4+, Chrome 111+, Firefox 128+. Check before shipping to older targets.

## v3 to v4 breakages models get wrong

- Renamed scale: `shadow-sm` -> `shadow-xs`, `shadow` -> `shadow-sm`; same for `rounded-sm/rounded`, `blur-sm/blur`, `drop-shadow`.
- `outline-none` -> `outline-hidden` (old one now truly sets `outline-style: none`).
- `ring` default width 3px -> 1px; use `ring-3` for old look. Default ring color is `currentColor`, not blue.
- Default border/divide color is `currentColor`, not gray-200. Set a base `border-color` or write `border-border` explicitly.
- `bg-opacity-*`, `text-opacity-*` etc. removed. Use `bg-black/50`.
- `flex-shrink-*`/`flex-grow-*` -> `shrink-*`/`grow-*`; `overflow-ellipsis` -> `text-ellipsis`.
- Important modifier goes at the end: `bg-red-500!` (leading `!` deprecated).
- CSS variable arbitrary values: `bg-(--my-var)`, not `bg-[--my-var]`.
- Stacked variants apply left-to-right (was right-to-left): `*:first:pt-0`.
- `theme()` in CSS replaced by `var(--color-*)`. Config JS theme is not read unless `@config "./tailwind.config.js"` is added (avoid).
- Buttons use `cursor: default`, not `pointer`; add `cursor-pointer` if the design wants it.
- `@apply` inside Vue/Svelte `<style>` or separate CSS modules needs `@reference "../app.css";`.
- Plugins load via `@plugin "..."`, not config. `tailwindcss-animate` -> `tw-animate-css` (`@import "tw-animate-css";`).
- Custom breakpoints/fonts/radii: `--breakpoint-3xl`, `--font-sans`, `--radius-lg` inside `@theme`.
- Need to reset a default namespace: `--color-*: initial;` inside `@theme`.

## Migration

Run `npx @tailwindcss/upgrade` first on a clean git tree, review the diff, then fix the items above by hand. It needs Node 20+.
