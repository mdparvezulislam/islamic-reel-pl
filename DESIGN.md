# DESIGN.md — `islamic-reel-pl` Desktop Studio UI Tokens

> **Aesthetic Direction:** DaVinci Resolve–inspired dark precision production studio accented with muted sacred brass/gold. Calm, dense, high-contrast, zero AI-slop gradients.

## 1. Color Tokens (CSS Custom Properties)
| Token | Value | Role |
|---|---|---|
| `--studio-bg` | `#0B0D10` | App canvas background |
| `--studio-surface` | `#12151B` | Sidebar, panels, cards |
| `--studio-surface-elevated` | `#181C24` | Popovers, active rows, inputs |
| `--studio-border` | `#232934` | Hairline 1px panel dividers |
| `--studio-border-strong` | `#323B4B` | Active focus / hover dividers |
| `--studio-text` | `#E8ECF2` | Primary readable body & titles |
| `--studio-text-muted` | `#8F9AAB` | Labels, metadata, secondary copy |
| `--studio-text-subtle` | `#647082` | Hints, timestamps |
| `--studio-accent` | `#D4A857` | Antique gold — active nav, locked badges, primary CTA |
| `--studio-accent-hover` | `#E3BC72` | Primary CTA hover |
| `--studio-accent-soft` | `rgba(212, 168, 87, 0.12)` | Subtle active highlight wash |
| `--status-verified` | `#34A87F` | Verified Hadith / healthy RAM / ready model |
| `--status-warning` | `#D9943B` | Cache nearing cap / pending review |
| `--status-danger` | `#D65A5A` | RAM critical / duplicate conflict / failed job |

## 2. Typography
- **UI Sans:** `Inter`, `-apple-system`, `SF Pro Text`, sans-serif
- **Bangla UI & Subtitles:** `Hind Siliguri`, sans-serif
- **Bangla Display:** `Li Ador Noirrit`, `Hind Siliguri`, sans-serif
- **Arabic:** `Amiri`, serif
- **Numeric / Metrics / Paths:** `JetBrains Mono`, `SF Mono`, monospace with `font-variant-numeric: tabular-nums`

## 3. Radii, Spacing & Elevation
- **Radii:** `6px` inputs/buttons, `8px` cards/panels, `9999px` status pills
- **Spacing Scale:** `4px` base unit (`4 / 8 / 12 / 16 / 20 / 24 / 32`)
- **Sidebar Width:** `244px` expanded (collapsible on smaller viewports)
- **Elevation:** Flat precision hairline borders (`1px solid var(--studio-border)`), no heavy drop shadows

## 4. Accessibility & Interaction Rules
- High-contrast `:focus-visible` ring (`2px solid var(--studio-accent)`, `outline-offset: 2px`)
- Minimum touch/click target `36px` desktop, `44px` primary buttons on compact widths
- Every icon-only control carries an explicit `aria-label`
- Respect `@media (prefers-reduced-motion: reduce)`
