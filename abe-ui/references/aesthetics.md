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

## Typography

- Pair a distinctive display font with a refined body font; vary between projects. Define as tokens (`--font-display`, `--font-body` in `@theme`).
- Load web fonts with `font-display: swap`, subset, few weights (CLS/LCP). For Thai pick a font with Thai glyphs (Noto Sans Thai, IBM Plex Sans Thai, Prompt, Sarabun) and test line-height.

## Color

- Dominant colors with ONE sharp accent beat evenly-distributed palettes.
- Contrast: text 4.5:1, large text/UI 3:1 on every surface, including muted text and accent-on-surface. Boldness never justifies failing contrast.
- Gradients/overlays use `color-mix()` on tokens so dark mode and themes still work. Keep text contrast over gradients and images; decoration is `aria-hidden`/CSS background, never content.

## Motion and layout pitfalls

- Respect reduced motion: wrap non-essential motion in `@media (prefers-reduced-motion: no-preference)` or use `motion-safe:`/`motion-reduce:`. No autoplay motion over 5s that cannot be paused.
- Animate only `transform` and `opacity`. Don't hide content behind a reveal that never fires without JS; keep the LCP element visible fast.
- `100vw` causes a horizontal scrollbar: use `overflow-x: clip` on the parent. Use `min-h-dvh`, not `100vh`, on mobile.
- Asymmetry/overlap must collapse to one column on small screens; DOM order must match reading order.
- `backdrop-filter` and large blurs are costly: few surfaces, never on scrolling lists.

## Checklist before delivering

- Clear, BOLD direction with ONE unforgettable visual moment, different from the last thing generated?
- Typography distinctive (not Inter/Roboto); palette intentional (not generic purple gradient)?
- Background creates atmosphere (not plain white); layout has spatial interest and works on mobile?
- Motion orchestrated, reduced-motion respected?
- Contrast and focus states pass in light and dark?
