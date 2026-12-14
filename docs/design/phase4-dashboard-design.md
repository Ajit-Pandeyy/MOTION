# Phase 4, Milestone 1 — Design Tokens & Component Hierarchy

**Reference:** `media_1797229277996_f4a0007f.jpg` (Light), `media_1797229300990_3cf0edc2.jpg` (Dark) — Dashboard UI Kit  
**Brand:** MOTION | **Tagline:** Stay in the motion.

---

## 1. Visual Translation From Reference to MOTION
- **Adopted:** Three-column desktop shell (collapsible left sidebar, central workspace, contextual right panel), `56px` compact top bar with breadcrumb + search + theme/notification/panel controls, restrained rounded surfaces (`12px–16px`), subtle hairline borders, soft active pill states, and charcoal dark mode (`#1C1C1C` / `#242424`) paired with crisp light mode (`#FFFFFF` / `#F7F9FB`).
- **Excluded:** Generic SaaS KPI cards, traffic/device/location charts, and contacts/activity feeds—replaced with announcement-first student discovery (`For You`, `Latest`, `Upcoming Deadlines`), category navigation aligned to MOTION's 8-category taxonomy, and contextual student panels (`Upcoming Deadlines`, `Recently Saved`, `Your Interests`, `Campus Updates`).

## 2. Design Tokens (Light & Dark)
- **Light Mode:** `--bg-canvas: #FFFFFF`, `--bg-surface: #F7F9FB`, `--bg-elevated: #FFFFFF`, `--bg-subtle: #F3F4F6`, `--border-subtle: rgba(28, 28, 28, 0.08)`, `--text-primary: #1C1C1C`, `--text-secondary: #6B7280`, `--text-muted: #9CA3AF`, `--accent: #1D4ED8`, `--accent-pastel: #E3F5FF`.
- **Dark Mode (`[data-theme="dark"]`):** `--bg-canvas: #1C1C1C`, `--bg-surface: #242424`, `--bg-elevated: #2A2A2C`, `--bg-subtle: rgba(255, 255, 255, 0.06)`, `--border-subtle: rgba(255, 255, 255, 0.10)`, `--text-primary: #F4F4F5`, `--text-secondary: #A1A1AA`, `--text-muted: #71717A`, `--accent: #60A5FA`, `--accent-pastel: rgba(96, 165, 250, 0.14)`.

## 3. Component Hierarchy & Reuse
- **Reused:** `Badge` (`src/components/ui/Badge.tsx`), `Card` (`src/components/ui/Card.tsx`), `StateBlock` (`src/components/ui/StateBlock.tsx`).
- **New:**
  - `ThemeContext` (`src/context/ThemeContext.tsx`) — persistent light/dark theme toggle (`localStorage` key `motion-theme`).
  - `DashboardShell` (`src/components/layout/DashboardShell.tsx`) — responsive 3-column shell with collapsible sidebar, mobile nav drawer, and collapsible right panel / drawer.
  - `Sidebar` (`src/components/layout/Sidebar.tsx`) — Workspace, Discover (all 8 taxonomy categories), and Personal navigation.
  - `TopBar` (`src/components/layout/TopBar.tsx`) — sidebar/panel toggles, breadcrumb, search (`⌘/` shortcut), theme toggle, notifications popover, and profile menu.
  - `RightPanel` (`src/components/layout/RightPanel.tsx`) — Upcoming Deadlines, Recently Saved, Your Interests, Campus Updates.
  - `AnnouncementCard` (`src/components/announcements/AnnouncementCard.tsx`) & `AnnouncementDetailModal` (`src/components/announcements/AnnouncementDetailModal.tsx`) — clean preview cards with bookmark toggle and detail view.
  - `mockAnnouncements` (`src/data/mockAnnouncements.ts`) — clearly labeled local mock data aligned with MOTION's 8 categories.
