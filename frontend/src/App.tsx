import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AdminShell } from "./components/layout/AdminShell";
import { DashboardShell } from "./components/layout/DashboardShell";
import { AuthProvider, ProtectedAdminRoute, ProtectedStudentRoute } from "./context/AuthContext";
import { AdminAnnouncementsPage } from "./pages/admin/AdminAnnouncementsPage";
import { AdminApprovalsPage } from "./pages/admin/AdminApprovalsPage";
import { AdminAuditLogsPage } from "./pages/admin/AdminAuditLogsPage";
import { AdminModerationPage } from "./pages/admin/AdminModerationPage";
import { AdminOverviewPage } from "./pages/admin/AdminOverviewPage";
import { AdminSourcesPage } from "./pages/admin/AdminSourcesPage";
import { AdminStudentsPage } from "./pages/admin/AdminStudentsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { InterestsPage } from "./pages/InterestsPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PendingApprovalPage } from "./pages/PendingApprovalPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TypographyPreviewPage } from "./pages/TypographyPreviewPage";
import { CATEGORY_META, type AnnouncementCategorySlug } from "./types/announcement";

export function AppRoutes() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/pending-approval" element={<PendingApprovalPage />} />
        <Route path="/typography-preview" element={<TypographyPreviewPage />} />

        <Route
          path="/dashboard"
          element={
            <ProtectedStudentRoute>
              <DashboardShell breadcrumbSection="Workspace" breadcrumbPage="Overview">
                {(ctx) => <OverviewPage ctx={ctx} />}
              </DashboardShell>
            </ProtectedStudentRoute>
          }
        />

        <Route
          path="/announcements"
          element={
            <ProtectedStudentRoute>
              <DashboardShell breadcrumbSection="Workspace" breadcrumbPage="All Updates">
                {(ctx) => (
                  <DashboardPage
                    ctx={ctx}
                    heading="All Updates"
                    subtitle="Browse all recent campus announcements across every category."
                  />
                )}
              </DashboardShell>
            </ProtectedStudentRoute>
          }
        />

        <Route
          path="/saved"
          element={
            <ProtectedStudentRoute>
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
            </ProtectedStudentRoute>
          }
        />

        {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => {
          const meta = CATEGORY_META[slug];
          return (
            <Route
              key={slug}
              path={`/discover/${meta.routeSlug}`}
              element={
                <ProtectedStudentRoute>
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
                </ProtectedStudentRoute>
              }
            />
          );
        })}

        <Route
          path="/interests"
          element={
            <ProtectedStudentRoute>
              <DashboardShell breadcrumbSection="Personal" breadcrumbPage="My Interests">
                {(ctx) => <InterestsPage ctx={ctx} />}
              </DashboardShell>
            </ProtectedStudentRoute>
          }
        />

        <Route
          path="/profile"
          element={
            <ProtectedStudentRoute>
              <DashboardShell breadcrumbSection="Personal" breadcrumbPage="My Profile">
                {(ctx) => <ProfilePage ctx={ctx} />}
              </DashboardShell>
            </ProtectedStudentRoute>
          }
        />

        <Route
          path="/settings"
          element={
            <ProtectedStudentRoute>
              <DashboardShell breadcrumbSection="Personal" breadcrumbPage="Settings">
                {() => <SettingsPage />}
              </DashboardShell>
            </ProtectedStudentRoute>
          }
        />

        <Route
          path="/admin"
          element={
            <ProtectedAdminRoute allowedRoles={["admin", "moderator"]}>
              <AdminShell title="Overview">
                <AdminOverviewPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/approvals"
          element={
            <ProtectedAdminRoute allowedRoles={["admin"]}>
              <AdminShell title="Approval Queue">
                <AdminApprovalsPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/students"
          element={
            <ProtectedAdminRoute allowedRoles={["admin"]}>
              <AdminShell title="Students">
                <AdminStudentsPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/moderation"
          element={
            <ProtectedAdminRoute allowedRoles={["admin", "moderator"]}>
              <AdminShell title="Moderation Queue">
                <AdminModerationPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/announcements"
          element={
            <ProtectedAdminRoute allowedRoles={["admin", "moderator"]}>
              <AdminShell title="Published Announcements">
                <AdminAnnouncementsPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/sources"
          element={
            <ProtectedAdminRoute allowedRoles={["admin"]}>
              <AdminShell title="Sources & Ingestion">
                <AdminSourcesPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />
        <Route
          path="/admin/audit-logs"
          element={
            <ProtectedAdminRoute allowedRoles={["admin"]}>
              <AdminShell title="Audit Logs">
                <AdminAuditLogsPage />
              </AdminShell>
            </ProtectedAdminRoute>
          }
        />

        {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => {
          const meta = CATEGORY_META[slug];
          return (
            <Route
              key={`redir-${slug}`}
              path={`/announcements/${meta.routeSlug}`}
              element={<Navigate to={`/discover/${meta.routeSlug}`} replace />}
            />
          );
        })}

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
