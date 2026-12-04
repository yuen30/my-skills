Read when the project has astro.config.* or .astro files.

# Astro

Astro เป็น **content-first** ส่ง **zero JavaScript by default** — ใช้ Islands สำหรับ interactive เท่านั้น

Detect version: `npm ls astro`. Docs: `https://docs.astro.build`. v4 -> v5 changed content collections and `output: 'hybrid'`; check the version before writing config.

## Iron laws

1. Static content in `.astro` components. Framework components (React/Vue/Svelte) only for interactive islands.
2. Structured content via content collections with Zod schema (`getCollection`/`getEntry`). Never `Astro.glob()` for typed content.
