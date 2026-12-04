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
- Load web fonts with `font-display: swap`, subset, few weights (CLS/LCP).
- Latin pairings to start from (vary per project): Playfair Display + Source Serif 4 (editorial), Clash Display + Satoshi (geometric), Space Mono + JetBrains Mono (technical).

### Thai fonts (ฟอนต์ไทย)

| Use | Font | Note |
|---|---|---|
| Headline, modern UI (loopless) | Prompt, Kanit | Strong, geometric; avoid for long body text |
| Body, app UI | IBM Plex Sans Thai, Noto Sans Thai | Pairs with IBM Plex Sans / Noto Sans Latin |
| Long-form, formal documents (looped) | Sarabun, IBM Plex Sans Thai Looped, Noto Sans Thai Looped | Most readable for paragraphs; government/official tone |

- Mixed Thai + Latin: put the Latin display face first and the Thai font as fallback, e.g. `--font-display: 'Clash Display', 'Prompt', sans-serif;` `--font-body: 'IBM Plex Sans Thai', 'Noto Sans Thai', sans-serif;`. Check Thai glyphs render from the intended font, not the system fallback.
- Load only the `thai` + `latin` subsets and 2–3 weights.

### Type scale (default)

| Role | font-size | weight | line-height | letter-spacing |
|---|---|---|---|---|
| Hero | `clamp(3rem, 8vw, 8rem)` | 900 | 0.9 (Latin) / 1.25 (Thai) | -0.03em (Latin) / 0 (Thai) |
| Section title | `clamp(2rem, 4vw, 4rem)` | 700 | 1.1 (Latin) / 1.35 (Thai) | 0 |
| Body | `clamp(1rem, 1.2vw, 1.25rem)` | 400 | 1.6 (Latin) / 1.75 (Thai) | 0 |

- Thai pitfall: tight line-height (< 1.2) clips stacked vowels and tone marks (สระบน/ล่าง, วรรณยุกต์), and negative letter-spacing breaks Thai clusters. Use the Thai values above for any text that may contain Thai.
- Define the scale as tokens in `@theme` (`--text-hero`, `--text-section`, `--text-body`), not per-component values.

## Color

- Dominant colors with ONE sharp accent beat evenly-distributed palettes.
- Contrast: text 4.5:1, large text/UI 3:1 on every surface, including muted text and accent-on-surface. Boldness never justifies failing contrast.
- Brand palettes below override the "distinctive palette" advice: every project belongs to TOA or Captain, so always use that company's palette and spend creativity on type, layout and motion instead.
- Before choosing or applying any colors, ASK the user which company the work is for (TOA or Captain). Do not infer it from the logo, repo name or existing styles, and do not pick a default. Wait for the answer before writing color tokens.

### Company palettes (TOA, Captain)

| Company (logo file) | Primary (dominant) | Accent | Neutral | Use |
|---|---|---|---|---|
| TOA (`logo.svg`) | `#003E92` blue | `#E50019` red | `#FFFFFF` | Blue surfaces/headers, red for one CTA or highlight per view |
| Captain (`logo_ct.svg`) | `#062D5D` navy | `#FEC500` yellow | `#FCFCFD` | Navy surfaces/text, yellow for CTA, badges, highlights |

- Define as tokens (`--color-brand`, `--color-brand-accent`, `--color-brand-fg`) in `@theme`; derive tints/shades with `color-mix()`, not new hex values. Pick the palette by company.
- Contrast (WCAG, measured): white on `#003E92` 9.98:1, white on `#E50019` 4.83:1 (AA body text, barely), white on `#062D5D` 13.63:1, `#062D5D` on `#FEC500` 8.57:1.
- Never: yellow `#FEC500` text on white (1.59:1), blue on red or red on blue (2.07:1). Yellow is a fill with navy text, not a text color on light backgrounds.
- Red `#E50019` is for accents and errors in the TOA palette; when red is the brand accent, give error states an icon/label too so they aren't confused with branding.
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
