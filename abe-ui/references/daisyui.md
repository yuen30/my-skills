Read when a project uses daisyUI (plugin, semantic classes like btn/card, data-theme themes).

Docs: https://daisyui.com/docs (components: /components/, themes: /docs/themes/). Check `npm ls daisyui` first; v4 and v5 differ.

## Rules

- v5 on Tailwind v4: register with `@plugin "daisyui";` in CSS after `@import "tailwindcss";`. v4 style `plugins: [require("daisyui")]` in `tailwind.config.js` is wrong for v5.
- Options go inline: `@plugin "daisyui" { themes: light --default, dark --prefersdark; }`. Only list themes actually used.
- Don't fight the plugin with `!` overrides on daisyUI classes.
- Custom themes: CSS variable blocks (`--color-primary`, `--radius-box`, `--size-field`) in a dedicated CSS file or the plugin block, not inline styles.

## Gotchas

- Themes switch with `data-theme` on `<html>` or any ancestor (scoped subtree works). There is no `.dark` class, and `dark:` utilities do not follow `data-theme` unless you add a matching `@custom-variant`; prefer theme tokens.
- v5 renamed things: `input-bordered`, `btn-group`, `form-control` and `label-text` from v4 are gone or changed. Check docs before copying v4 snippets. Input/select are bordered by default in v5.
- Daisy gives styling only, not ARIA or keyboard behavior. `modal` should use native `<dialog>` (focus trap built in); `dropdown`, `tabs` need correct roles/`aria-*`. A class name does not make a component accessible.
