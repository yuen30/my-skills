Read when designing a new look, landing page, or anything that should feel distinctive rather than default — typography, color, motion, layout.

## Core Philosophy

สร้าง UI ที่ **unforgettable** ไม่ใช่ generic "AI slop" ที่ดูเหมือนกันทุกที่ ทุก design ต้องมี **clear conceptual direction** และ execute ด้วย **precision**

**Bold maximalism** และ **refined minimalism** ทั้งคู่ใช้ได้ key คือ **intentionality** ไม่ใช่ intensity

Every design must answer: **"What's the ONE thing someone will remember?"**

Scope: this applies to new or marketing/brand surfaces. In an existing product, an established design system or shadcn/daisyUI theme wins over these opinions; express the direction through tokens, not by overriding components.

## NEVER (generic AI aesthetics)

| Banned | Why |
|--------|-----|
| Inter, Roboto, Arial, system fonts as the display/brand face | Overused, zero personality |
| Purple gradients on white backgrounds | Cliché AI-generated look |
| Predictable card grids with rounded corners | Cookie-cutter, no context |
| Space Grotesk as default | Converging on same choice |
| Evenly-distributed pastel palettes | Timid, forgettable |
| Generic hero + 3-column features layout | Template aesthetic |

## Design thinking (before coding)

1. **Context:** purpose, audience (what they expect and don't), constraints (framework, performance, accessibility).
2. **Commit to a BOLD direction.** Pick an extreme and commit fully: brutally minimal, maximalist chaos, retro-futuristic, organic/natural, luxury/refined, playful/toy-like, editorial/magazine, brutalist/raw, art deco/geometric, soft/pastel, industrial/utilitarian, cyberpunk/glitch.
3. **ONE signature element:** a dramatic typographic moment, an unexpected color combination, a surprising interaction, an unconventional layout, or a distinctive texture.

Match implementation to vision: maximalist means elaborate code and layered effects; minimalist means restraint, precision, few elements done perfectly; editorial means a strong type system and grid; brutalist means raw HTML and intentional ugliness.

## Typography

- NEVER default to Inter, Roboto, Arial, system-ui. ALWAYS pair a distinctive display font with a refined body font. Vary choices between projects.
- Pairings as direction, not defaults: Playfair Display + Source Serif 4 (editorial luxury), Clash Display + Satoshi (bold geometric), Space Mono + JetBrains Mono (retro-technical).
- Define fonts as tokens (`--font-display`, `--font-body` via `@theme`), not per-component.
- Dramatic scale makes hierarchy: hero `clamp(3rem, 8vw, 8rem)`, weight 900, line-height 0.9, tracking -0.03em; section `clamp(2rem, 4vw, 4rem)`, 700, 1.1; body `clamp(1rem, 1.2vw, 1.25rem)`, 1.6.
- Load web fonts with `font-display: swap` and subset; limit weights (CLS/LCP). For Thai content pick a font that has Thai glyphs (e.g. Noto Sans Thai, IBM Plex Sans Thai, Prompt, Sarabun) and test line-height.

## Color & theme

- Commit to a cohesive palette. Dominant colors with ONE sharp accent beat timid evenly-distributed palettes. Alternate light and dark across projects.
- Bold example: near-black bg, slightly lighter surface, off-white text, muted gray text, one hot accent (orange-red). Refined example: cream bg, white surface, near-black text, one deep red accent, warm border.
- Define the palette as theme tokens in OKLCH (see theming.md / tailwind-v4.md), never hex literals in components or CSS.
- Accessibility: text 4.5:1, large text/UI 3:1 on every surface, including muted text and accent-on-surface. Boldness never justifies failing contrast.
