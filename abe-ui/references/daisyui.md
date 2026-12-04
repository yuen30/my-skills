Read when a project uses daisyUI (plugin, semantic classes like btn/card, data-theme themes).

Docs: https://daisyui.com/docs (components: /components/, themes: /docs/themes/). Check `npm ls daisyui` first; v4 and v5 differ.

## Rules

- Never mix daisyUI and shadcn/ui in one project. If heavy per-component overrides are needed everywhere, raise it as a decision (shadcn's copy-in-source fits better) instead of layering both.
- v5 on Tailwind v4: register with `@plugin "daisyui";` in CSS after `@import "tailwindcss";`. v4 style `plugins: [require("daisyui")]` in `tailwind.config.js` is wrong for v5.
- Options go inline: `@plugin "daisyui" { themes: light --default, dark --prefersdark; }`. Only list themes actually used.
- Prefer semantic classes (`btn`, `card`, `input`) over hand-built utility stacks; plain Tailwind utilities still compose alongside.
- Use theme colors (`bg-base-100`, `text-base-content`, `btn-primary`), never hardcoded Tailwind palette colors or hex, or theme switching breaks.
- Don't fight the plugin with `!` overrides on daisyUI classes.
- Custom themes: CSS variable blocks (`--color-primary`, `--radius-box`, `--size-field`) in a dedicated CSS file or the plugin block, not inline styles.

## Gotchas

- Themes switch with `data-theme` on `<html>` or any ancestor (scoped subtree works). No `.dark` class or `@custom-variant dark` wiring. `dark:` utilities do not follow `data-theme` unless you add a matching `@custom-variant`; prefer theme tokens instead.
- v5 renamed things: `input-bordered`, `btn-group`, `form-control` and `label-text` from v4 are gone or changed. Check docs before copying v4 snippets. Input/select are bordered by default in v5.
- Daisy gives styling only, not ARIA or keyboard behavior. `modal` should use native `<dialog>` (focus trap built in); `dropdown`, `tabs` need correct roles/`aria-*`. A class name does not make a component accessible.
