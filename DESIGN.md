# DESIGN.md — `islamic-reel-pl` Studio Design Tokens (Sweet Light & Studio Dark)

> **Aesthetic Direction:** Peaceful editorial Islamic craft — pairing a **Premium Sweet Light Mode** (warm alabaster pearl, ivory cards, honey-gold brass, botanical sage-emerald, soft rose-sandstone hover washes) with a **Studio Dark Mode** (DaVinci Resolve obsidian & antique gold). Toggleable live in the header & Settings.

## 1. Color Tokens — Light Theme (`html[data-theme="light"]`, default)
| Token | Hex / Value | Role |
|---|---|---|
| `--studio-bg` | `#FAF7F2` | Warm alabaster pearl canvas |
| `--studio-surface` | `#FFFFFF` | Crisp ivory sidebar, panels, cards |
| `--studio-surface-elevated` | `#F4EFE7` | Soft warm sandstone hover, active rows, wells |
| `--studio-border` | `#E6DDD0` | Subtle warm hairline dividers |
| `--studio-border-strong` | `#D2C5B3` | Focus/active borders |
| `--studio-text` | `#241F1A` | Deep espresso-slate ink (WCAG AAA contrast) |
| `--studio-text-muted` | `#665B4F` | Warm taupe labels & secondary copy (contrast ≥ 6.1:1) |
| `--studio-text-subtle` | `#84786A` | Timestamps, hints |
| `--studio-accent` | `#B07B27` | Sweet honey-gold / saffron brass primary CTA & active state |
| `--studio-accent-hover` | `#96661C` | Pressed/hover saffron brass |
| `--studio-accent-soft` | `#FBF1DC` | Soft honey cream active wash |
| `--studio-accent-ink` | `#FFFFFF` | Crisp ink on solid gold button |
| `--studio-sweet-rose` | `#B86B77` | Gentle dusty-rose decorative accent (pills/tags only) |
| `--studio-sweet-rose-soft` | `#F9ECEF` | Soft blush pill wash |
| `--status-verified` | `#228562` | Botanical sage-emerald verified / healthy RAM |
| `--status-verified-soft` | `#E7F5EE` | Soft mint-sage pill background |
| `--status-warning` | `#B86B1F` | Warm apricot pending / cache notice |
| `--status-warning-soft` | `#FDF2E4` | Soft peach-cream pill background |
| `--status-danger` | `#B8434A` | Soft berry-coral error / duplicate conflict |
| `--status-danger-soft` | `#FBEBEC` | Soft rose-alert pill background |

## 2. Color Tokens — Dark Theme (`html[data-theme="dark"]`)
| Token | Hex / Value | Role |
|---|---|---|
| `--studio-bg` | `#0B0D10` | Studio obsidian canvas |
| `--studio-surface` | `#12151B` | Sidebar, panels, cards |
| `--studio-surface-elevated` | `#181C24` | Popovers, active rows, inputs |
| `--studio-border` | `#232934` | Hairline 1px panel dividers |
| `--studio-border-strong` | `#323B4B` | Active focus / hover dividers |
| `--studio-text` | `#E8ECF2` | Primary readable body & titles |
| `--studio-text-muted` | `#98A3B3` | Labels, metadata, secondary copy |
| `--studio-text-subtle` | `#748091` | Hints, timestamps |
| `--studio-accent` | `#D4A857` | Antique gold — active nav, locked badges, primary CTA |
| `--studio-accent-hover` | `#E3BC72` | Primary CTA hover |
| `--studio-accent-soft` | `rgba(212, 168, 87, 0.14)` | Subtle active highlight wash |
| `--studio-accent-ink` | `#12100C` | Dark espresso ink on bright gold button |
| `--studio-sweet-rose` | `#D98F9A` | Soft muted rose accent |
| `--studio-sweet-rose-soft` | `rgba(217, 143, 154, 0.14)` | Soft blush pill wash |
| `--status-verified` | `#34A87F` | Verified Hadith / healthy RAM / ready model |
| `--status-verified-soft` | `rgba(52, 168, 127, 0.14)` | Pill wash |
| `--status-warning` | `#D9943B` | Cache nearing cap / pending review |
| `--status-warning-soft` | `rgba(217, 148, 59, 0.14)` | Pill wash |
| `--status-danger` | `#D65A5A` | RAM critical / duplicate conflict / failed job |
| `--status-danger-soft` | `rgba(214, 90, 90, 0.14)` | Pill wash |

## 3. Typography & Layout Rules
- **UI Sans:** `Inter`, `-apple-system`, `SF Pro Text`, sans-serif
- **Bangla UI & Subtitles:** `Hind Siliguri`, sans-serif
- **Arabic (with Harakat):** `Amiri`, serif
- **Numeric / Metrics / Hashes:** `JetBrains Mono`, `SF Mono`, monospace (`font-variant-numeric: tabular-nums`)
- **Radii:** `8px` inputs/buttons, `12px` cards/panels, `9999px` status pills
- **Elevation (Light):** Gentle warm shadow `0 1px 2px rgba(36,31,26,0.04), 0 4px 12px rgba(36,31,26,0.03)` + `1px` warm border
- **Elevation (Dark):** Flat hairline `1px` borders
- **Accessibility:** `:focus-visible` ring `2px solid var(--studio-accent)`, minimum `4.5:1` contrast, `44px` mobile primary tap targets, `@media (prefers-reduced-motion: reduce)`
