import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { DashboardShell } from "./components/layout/DashboardShell";
import { DashboardPage } from "./pages/DashboardPage";
import { InterestsPage } from "./pages/InterestsPage";
import { LandingPage } from "./pages/LandingPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ProfilePage } from "./pages/ProfilePage";
import { SettingsPage } from "./pages/SettingsPage";
import { TypographyPreviewPage } from "./pages/TypographyPreviewPage";
import { CATEGORY_META, type AnnouncementCategorySlug } from "./types/announcement";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/typography-preview" element={<TypographyPreviewPage />} />

      <Route
        path="/dashboard"
        element={
          <DashboardShell breadcrumbSection="Workspace" breadcrumbPage="Overview">
            {(ctx) => <OverviewPage ctx={ctx} />}
          </DashboardShell>
        }
      />

      <Route
        path="/announcements"
        element={
          <DashboardShell breadcrumbSection="Workspace" breadcrumbPage="All Updates">
            {(ctx) => (
              <DashboardPage
                ctx={ctx}
                heading="All Updates"
                subtitle="Browse all recent campus announcements across every category."
              />
            )}
          </DashboardShell>
        }
      />

      <Route
        path="/saved"
        element={
          <DashboardShell breadcrumbSection="Workspace" breadcrumbPage="Saved">
            {(ctx) => (
              <DashboardPage
                ctx={ctx}
                savedOnly
                heading="Saved Announcements"
                subtitle="Bookmarked opportunities and upcoming deadlines for quick reference."
              />
            )}
          </DashboardShell>
        }
      />

      {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => {
        const meta = CATEGORY_META[slug];
        return (
          <Route
            key={slug}
            path={`/discover/${meta.routeSlug}`}
            element={
              <DashboardShell breadcrumbSection="Discover" breadcrumbPage={meta.label}>
                {(ctx) => (
                  <DashboardPage
                    ctx={ctx}
                    forcedCategory={slug}
                    heading={meta.label}
                    subtitle={`Filtered view for ${meta.label} announcements.`}
                  />
                )}
              </DashboardShell>
            }
          />
        );
      })}

      <Route
        path="/interests"
        element={
          <DashboardShell breadcrumbSection="Personal" breadcrumbPage="My Interests">
            {(ctx) => <InterestsPage ctx={ctx} />}
          </DashboardShell>
        }
      />

      <Route
        path="/profile"
        element={
          <DashboardShell breadcrumbSection="Personal" breadcrumbPage="My Profile">
            {(ctx) => <ProfilePage ctx={ctx} />}
          </DashboardShell>
        }
      />

      <Route
        path="/settings"
        element={
          <DashboardShell breadcrumbSection="Personal" breadcrumbPage="Settings">
            {() => <SettingsPage />}
          </DashboardShell>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
