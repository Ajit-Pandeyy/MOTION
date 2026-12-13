# Visual Reference Analysis & Design System Direction

**Brand:** MOTION  
**Tagline:** Stay in the motion.  
**Date:** 2026-12-13  

---

## 1. Inspected Visual References

### Reference A: Oklean Elegant Sans Serif Typeface Showcase (Attached Screenshots)
- **Source:** `media_1797170812098_0e8d0df5.png`, `media_1797170829336_b7cff903.jpg` (`figma.com/community/file/1483793359340840583`)
- **Observed Visual Characteristics:**
  - **Canvas & Surfaces:** A calm off-white / soft cool-gray outer canvas (`#F5F5F7`) framing crisp pure-white (`#FFFFFF`) content cards with subtle hairline borders (`1px solid rgba(0, 0, 0, 0.08)`).
  - **Typography & Hierarchy:** High-contrast, geometric-humanist sans-serif display typography (`#111113`) paired with wide-tracked uppercase micro-labels (`letter-spacing: 0.14em`, `11px–12px`) for categories, metadata, and section dividers.
  - **Editorial Metadata Grids:** Clean 4-column bottom/inline metadata strips (e.g., `Category | Organizer | Deadline | Status`) separated by quiet whitespace rather than heavy boxes.
  - **Hairline Rules & Section Anchors:** Thin horizontal rules (`1px`) with inline section labels (`Basic Latin ──────`) that organize dense information calmly.
  - **Ambient Accent Restraint:** In slide 2, a single soft warm rose-to-amber wash appears in the corner of a white surface, fading cleanly into white.

### Reference B: Dashboard Neumorphism Sales Management Preview (Link Only)
- **Source:** `figma.com/community/file/1580581573915195230`
- **Limitation Documented:** No screenshot was attached for this reference. Following the project constraint to document unavailable attachments and make the smallest reasonable assumption rather than inventing a new visual direction, we adopt only the **structural and tactile clarity** implied by a refined light-surface management dashboard:
  - Soft, layered neutral surfaces (canvas → elevated card → subtle inset control/pill).
  - Crisp, restrained depth (micro-shadows + 1px hairline borders instead of heavy muddy neumorphic shadows that hurt contrast).
  - Clear KPI/status strip at the top, left sidebar navigation, and scannable list/detail regions.

---

## 2. What to Carry Into MOTION vs. What Not to Copy

| Carry Into MOTION | Do Not Copy Literally |
|---|---|
| Crisp white cards on a calm `#F5F5F7` neutral canvas | Large empty specimen hero areas or decorative circular seals |
| Strong typographic contrast (`#111113` primary, `#5E626B` secondary) | Display-only geometric letterforms that sacrifice body legibility |
| Wide-tracked uppercase micro-labels for categories, deadlines, and section headers | Multi-color gradient washes behind dense readable text or tables |
| 1px hairline borders, subtle surface elevation, and tabular numerals for dates/counts | Heavy/low-contrast neumorphic inner-outer shadows |
| 4-column editorial metadata rows (Organizer, Deadline, Mode, Eligibility) | Proprietary Apple UI chrome or generic SaaS dark-sidebar/neon-accent templates |

---

## 3. Derived Design Tokens

### Color Roles (Light Mode Primary)
- **Canvas:** `--color-bg-canvas: #F5F5F7`
- **Primary Surface (Cards, Panels):** `--color-bg-surface: #FFFFFF`
- **Subtle / Inset Surface (Inputs, Pills, Hover):** `--color-bg-subtle: #F0F1F4`
- **Elevated / Active Surface:** `--color-bg-elevated: #FFFFFF`
- **Hairline Border:** `--color-border-subtle: rgba(17, 17, 19, 0.08)`
- **Strong Border (Focus/Active):** `--color-border-strong: rgba(17, 17, 19, 0.18)`
- **Text Primary:** `--color-text-primary: #111113`
- **Text Secondary:** `--color-text-secondary: #555861`
- **Text Muted / Micro-label:** `--color-text-muted: #7C808A`
- **Brand / Interactive Accent (Deep Slate-Cobalt):** `--color-accent: #1D4ED8` (hover `#1E40AF`, subtle tint `#EFF6FF`)
- **Semantic Status:**
  - Success / Synced: `#15803D` (tint `#F0FDF4`)
  - Warning / Deadline Soon: `#B45309` (tint `#FFFBEB`)
  - Danger / Error / Expired: `#B91C1C` (tint `#FEF2F2`)

### Typography Scale
- **Font Family (UI & Body):** `'Inter', -apple-system, BlinkMacSystemFont, 'SF Pro Text', system-ui, sans-serif`
- **Font Family (Display):** `'Plus Jakarta Sans', 'Inter', -apple-system, sans-serif`
- **Font Family (Mono / Metadata / Codes):** `'JetBrains Mono', ui-monospace, SFMono-Regular, monospace`
- **Scale:**
  - `display-lg`: `2rem` (32px), weight `600`, tracking `-0.025em`, line-height `1.15`
  - `heading-md`: `1.25rem` (20px), weight `600`, tracking `-0.015em`, line-height `1.3`
  - `title-sm`: `0.9375rem` (15px), weight `600`, tracking `-0.01em`, line-height `1.4`
  - `body`: `0.875rem` (14px), weight `400`, line-height `1.55`
  - `caption`: `0.75rem` (12px), weight `500`, line-height `1.4`
  - `micro`: `0.6875rem` (11px), weight `600`, tracking `0.10em`, uppercase

### Spacing, Radii & Elevation
- **Spacing Scale:** `4px` base unit (`4, 8, 12, 16, 20, 24, 32, 48, 64`)
- **Corner Radii:**
  - `--radius-sm: 6px` (badges, small buttons)
  - `--radius-md: 10px` (inputs, nav items)
  - `--radius-lg: 14px` (cards, panels)
  - `--radius-full: 9999px` (pills, status dots)
- **Shadows (Restrained):**
  - `--shadow-card: 0 1px 2px rgba(17, 17, 19, 0.04), 0 0 0 1px rgba(17, 17, 19, 0.06)`
  - `--shadow-elevated: 0 8px 24px rgba(17, 17, 19, 0.06), 0 0 0 1px rgba(17, 17, 19, 0.08)`

---

## 4. Component & Page Direction
- **App Shell:** Clean top bar (`56px` height) with MOTION wordmark + `"Stay in the motion."` subtle descriptor, global search trigger, and connection status pill; left sidebar (`240px` desktop, collapsible drawer mobile) with crisp 1px right border.
- **Announcement Card:** Pure white surface, 1px hairline border, category micro-label + deadline badge on top row, strong title (`15px`), concise 2-line summary, and a 4-column metadata strip (`Organizer`, `Deadline`, `Mode`, `Eligibility`) at the bottom.
- **States:** Every data view explicitly handles `loading` (quiet skeleton), `empty` (clear next step), `error` (actionable retry), and `disconnected` (Outlook connection CTA).
- **Accessibility:** Semantic landmarks (`<header>`, `<nav>`, `<main>`), visible `2px` focus rings, WCAG AA contrast (`>= 4.5:1`), and `@media (prefers-reduced-motion: reduce)` support.
