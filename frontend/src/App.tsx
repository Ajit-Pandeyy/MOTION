import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { StateBlock } from "./components/ui/StateBlock";
import { DashboardPage } from "./pages/DashboardPage";
import { LandingPage } from "./pages/LandingPage";
import { SettingsPage } from "./pages/SettingsPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route
        path="/dashboard"
        element={
          <AppShell>
            <DashboardPage />
          </AppShell>
        }
      />
      <Route
        path="/announcements"
        element={
          <AppShell>
            <StateBlock
              eyebrow="Feed"
              title="All Announcements"
              description="Searchable and filterable canonical announcements will be populated in Phase 4."
            />
          </AppShell>
        }
      />
      <Route
        path="/saved"
        element={
          <AppShell>
            <StateBlock
              eyebrow="Bookmarks"
              title="Saved Announcements"
              description="Bookmarked opportunities and upcoming deadlines will appear here."
            />
          </AppShell>
        }
      />
      <Route
        path="/settings"
        element={
          <AppShell>
            <SettingsPage />
          </AppShell>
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
