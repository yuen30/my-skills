Read when designing a new look, landing page, or anything that should feel distinctive rather than default — motion, spatial composition, backgrounds, final checklist.

## Motion

- CSS-only for plain HTML; Motion library (`motion/react`, formerly Framer Motion) in React when already present. Don't add it just for a fade.
- One well-orchestrated page load with staggered reveals beats scattered micro-interactions. Focus on high-impact moments.
- Stagger: shared `reveal` keyframe (opacity 0 + translateY(20px) to rest), ~0.8s, `cubic-bezier(0.16, 1, 0.3, 1)`, `animation-fill-mode: both`, delays 0.1s steps via `nth-child`.
- Hover should surprise but stay cheap: lift + slight rotate with soft deep shadow on cards; sliding underline (`::after` translateX(-101% to 0)) on links.
- Animate only `transform` and `opacity` (INP/jank). No layout-property animation.
- Accessibility (required): wrap non-essential motion in `@media (prefers-reduced-motion: no-preference)` or use `motion-safe:`/`motion-reduce:`. No autoplay motion that cannot be paused if it runs > 5s.
- Don't hide content behind a reveal that never fires without JS; keep LCP element visible quickly.

## Spatial composition

- Unexpected layouts: asymmetry, overlap, diagonal flow, grid-breaking elements.
- Generous negative space OR controlled density, not in-between.
- Techniques: asymmetric grid (`1fr 2fr`), overlap via negative margin + `relative z-10`, full-bleed breakout (`width: 100vw; margin-left: calc(-50vw + 50%)`), dramatic hero padding.
- Pitfalls: `100vw` causes horizontal scrollbar (use `overflow-x: clip` on the parent); use `min-h-dvh` not `100vh` on mobile; check overlaps and asymmetry collapse to one column on small screens; DOM order must still match reading order.

## Backgrounds & visual details

- Create atmosphere and depth. Never default to flat white/gray. Match effects to the aesthetic.
- Layer: gradient mesh (stacked low-alpha radial gradients over the bg token), noise overlay (~0.03 opacity, `pointer-events: none`), geometric patterns (dot grid 24px), multi-layer shadows (four stacked, small to large, low alpha), glassmorphism only when appropriate (`backdrop-filter: blur(12px)` + 1px translucent border).
- Colors come from tokens or `color-mix()` on tokens, not hex/rgba literals, so dark mode and themes still work.
- `backdrop-filter` and large blurs are costly: limit to a few surfaces, avoid on scrolling lists.
- Noise/decoration is `aria-hidden` / CSS background, never content; keep text contrast over gradients and images.

## Checklist before delivering

- Clear, BOLD aesthetic direction?
- Typography distinctive (not Inter/Roboto)?
- Palette intentional (not generic purple gradient)?
- At least ONE unforgettable visual moment?
- Animations orchestrated, not scattered; reduced-motion respected?
- Layout has spatial interest (not just stacked cards) and works on mobile?
- Background creates atmosphere (not plain white)?
- Contrast and focus states pass in light and dark?
- Feels genuinely DESIGNED for this context, and different from the last thing generated?
