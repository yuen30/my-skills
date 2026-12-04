Read when the project has astro.config.* or .astro files. Other Astro topics: fetch version-matched docs at docs.astro.build.

# Astro

Astro เป็น **content-first** ส่ง **zero JavaScript by default** — ใช้ Islands สำหรับ interactive เท่านั้น

Detect version: `npm ls astro`. Docs: `https://docs.astro.build`. v4 -> v5 changed content collections and `output: 'hybrid'` (see sub-files); check the version before writing config.

## Iron laws

1. Static content in `.astro` components. Framework components (React/Vue/Svelte) only for interactive islands.
2. Structured content via content collections with Zod schema (`getCollection`/`getEntry`). Never `Astro.glob()` for typed content.
3. Every island has an intentional `client:*` directive. Never `client:load` on everything: `client:load` critical UI, `client:idle` non-urgent, `client:visible` below fold/heavy, `client:media` viewport-specific, `client:only="<framework>"` no SSR. Footers/sidebars/static UI should not be islands at all.
4. Images via `<Image>` from `astro:assets`, never raw `<img>` (no optimization, format conversion, or size inference). Remote images need `inferSize` or width/height, and an allowed domain.
5. TypeScript strict; Tailwind utility classes, no inline styles (project convention).

## References

- Project structure: use the `project-structure` skill (references/astro.md).
