# MOTION — Brand Identity & Landing Page

**Date:** 2026-12-14  
**Tagline:** Stay in the motion.

---

## 1. Logo Design Decisions
- **Standalone M Symbol (`MotionMark`):** Bold geometric `M` silhouette with an upper forward-leaning chevron cut, sharp terminals, and no enclosing circle/box—legible from `16px` (favicon) to `48px+`.
- **Custom MOTION Wordmark (`MotionWordmark`):** Hand-crafted geometric SVG paths (`skewX(-11)` forward slant) with selective diagonal speed cuts on `T`, `I`, and `N` terminals, tight letter spacing, and uniform stroke weight. Uses `currentColor` in React so it adapts automatically between light (`#1C1C1C`) and dark (`#F4F4F5`) themes.
- **Replaced:** Old circular/box `M` placeholder and Syncopate text wordmark in `Sidebar.tsx` and `LandingPage.tsx`.

## 2. SVG Asset Locations
- `frontend/public/brand/motion-mark-dark.svg` (black on transparent)
- `frontend/public/brand/motion-mark-light.svg` (light `#F4F4F5` on transparent)
- `frontend/public/brand/motion-wordmark-dark.svg` (black on transparent)
- `frontend/public/brand/motion-wordmark-light.svg` (light `#F4F4F5` on transparent)
- `frontend/public/favicon.svg` (adaptive `prefers-color-scheme` M mark, wired in `frontend/index.html`)

## 3. Reusable Components & Landing Page Structure
- **Reusable Brand Component:** `frontend/src/components/brand/MotionLogo.tsx` (`MotionMark`, `MotionWordmark`, `MotionLogo`).
- **Landing Page (`/` — `frontend/src/pages/LandingPage.tsx`):**
  1. Minimal top navigation (`MotionLogo`, `Product`, `How it works`, `For students`, theme toggle, `Sign in` → `/settings`, `Get Started` → `/dashboard`).
  2. Editorial hero (`Stay ahead of what's happening.`, `Explore MOTION` → `/dashboard`, `See how it works` → `#how-it-works`).
  3. 3-column miniature product preview (`#product`, clearly labeled `Interactive Preview · Sample Data`).
  4. `What MOTION brings together` (7 core categories linking to `/discover/:slug`).
  5. `How It Works` (`01 Collect`, `02 Understand`, `03 Discover`).
  6. `Personalization` (`Branch`, `Academic year`, `Semester`, `Interests`, `Career goals`).
  7. Final CTA (`Don't miss your next opportunity.`).
  8. Minimal footer (`MotionLogo`, `Overview`, `All Updates`, `Settings`, `Typography Preview`, `© 2026 MOTION`).

## 4. Validation
- Verified via Vitest (`npm test`), TypeScript (`tsc -b`), Vite build (`npm run build`), and browser inspection of `/` and `/dashboard` in Light Mode, Dark Mode, and Mobile (`390×844`) viewports.
