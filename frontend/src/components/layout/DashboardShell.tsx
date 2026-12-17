import { useCallback, useEffect, useState, type ReactNode } from "react";
import { fetchAnnouncements, fetchUpcomingAnnouncements } from "../../api/announcements";
import {
  addBookmark,
  fetchAuthMe,
  fetchBookmarks,
  fetchPreferences,
  fetchProfile,
  removeBookmark,
  type ApiPreferences,
  type ApiProfile,
} from "../../api/user";
import { DEFAULT_INTERESTS } from "../../data/mockAnnouncements";
import type { AnnouncementItem } from "../../types/announcement";
import { AnnouncementDetailModal } from "../announcements/AnnouncementDetailModal";
import { RightPanel } from "./RightPanel";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

export interface DashboardShellContext {
  announcements: AnnouncementItem[];
  upcomingAnnouncements: AnnouncementItem[];
  loading: boolean;
  error: string | null;
  reload: () => void;
  isAuthenticated: boolean;
  userLoading: boolean;
  profile: ApiProfile | null;
  setProfile: (p: ApiProfile) => void;
  preferences: ApiPreferences | null;
  setPreferences: (p: ApiPreferences) => void;
  bookmarks: AnnouncementItem[];
  bookmarksLoading: boolean;
  bookmarkError: string | null;
  savedIds: string[];
  onToggleSave: (id: string) => void;
  onSelectAnnouncement: (item: AnnouncementItem) => void;
  searchQuery: string;
}

interface DashboardShellProps {
  breadcrumbSection: string;
  breadcrumbPage: string;
  children: (ctx: DashboardShellContext) => ReactNode;
}

export function DashboardShell({
  breadcrumbSection,
  breadcrumbPage,
  children,
}: DashboardShellProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [rightPanelOpen, setRightPanelOpen] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth >= 1024 : true
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedItem, setSelectedItem] = useState<AnnouncementItem | null>(null);

  const [announcements, setAnnouncements] = useState<AnnouncementItem[]>([]);
  const [upcomingAnnouncements, setUpcomingAnnouncements] = useState<AnnouncementItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [userLoading, setUserLoading] = useState(true);
  const [profile, setProfile] = useState<ApiProfile | null>(null);
  const [preferences, setPreferences] = useState<ApiPreferences | null>(null);
  const [bookmarks, setBookmarks] = useState<AnnouncementItem[]>([]);
  const [bookmarksLoading, setBookmarksLoading] = useState(false);
  const [bookmarkError, setBookmarkError] = useState<string | null>(null);
  const [localSavedIds, setLocalSavedIds] = useState<string[]>([]);

  const reload = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      fetchAnnouncements({ page_size: 50 }, controller.signal),
      fetchUpcomingAnnouncements(10, controller.signal),
    ])
      .then(([listRes, upcomingRes]) => {
        setAnnouncements(listRes.items);
        setUpcomingAnnouncements(upcomingRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load announcements.");
        setLoading(false);
      });

    return () => controller.abort();
  }, [reloadTick]);

  useEffect(() => {
    const controller = new AbortController();
    setUserLoading(true);

    fetchAuthMe(controller.signal).then(async (me) => {
      if (controller.signal.aborted) return;
      if (!me) {
        setIsAuthenticated(false);
        setProfile(null);
        setPreferences(null);
        setBookmarks([]);
        setUserLoading(false);
        return;
      }

      setIsAuthenticated(true);
      setBookmarksLoading(true);
      try {
        const [prof, prefs, bms] = await Promise.all([
          fetchProfile(controller.signal),
          fetchPreferences(controller.signal),
          fetchBookmarks(controller.signal),
        ]);
        if (!controller.signal.aborted) {
          setProfile(prof);
          setPreferences(prefs);
          setBookmarks(bms);
          setBookmarkError(null);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setBookmarkError(err instanceof Error ? err.message : "Failed to load user data.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setBookmarksLoading(false);
          setUserLoading(false);
        }
      }
    });

    return () => controller.abort();
  }, [reloadTick]);

  const savedIds = isAuthenticated ? bookmarks.map((b) => b.id) : localSavedIds;

  const handleToggleSave = async (id: string) => {
    if (!isAuthenticated) {
      setLocalSavedIds((prev) =>
        prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
      );
      return;
    }

    setBookmarkError(null);
    const alreadySaved = bookmarks.some((b) => b.id === id);
    try {
      if (alreadySaved) {
        await removeBookmark(id);
        setBookmarks((prev) => prev.filter((b) => b.id !== id));
      } else {
        const created = await addBookmark(id);
        setBookmarks((prev) => [created, ...prev.filter((b) => b.id !== id)]);
      }
    } catch (err) {
      // Never silently fall back to local persistence when authenticated API fails
      setBookmarkError(err instanceof Error ? err.message : "Failed to update bookmark.");
    }
  };

  const panelInterests =
    isAuthenticated && preferences
      ? [
          ...preferences.opportunity_interests,
          ...preferences.technology_interests,
          ...preferences.career_domains,
        ].slice(0, 6)
      : DEFAULT_INTERESTS;

  return (
    <div className="flex min-h-screen bg-[var(--color-bg-canvas)] text-[var(--color-text-primary)]">
      <Sidebar
        collapsed={sidebarCollapsed}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        savedCount={savedIds.length}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          breadcrumbSection={breadcrumbSection}
          breadcrumbPage={breadcrumbPage}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onToggleSidebar={() => setSidebarCollapsed((c) => !c)}
          onToggleMobileMenu={() => setMobileMenuOpen(true)}
          onToggleRightPanel={() => setRightPanelOpen((o) => !o)}
          rightPanelOpen={rightPanelOpen}
        />

        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 px-4 py-6 sm:px-7">
            {bookmarkError ? (
              <div
                role="alert"
                className="mx-auto mb-4 max-w-3xl rounded-[var(--radius-md)] border border-[var(--color-danger)]/30 bg-[var(--color-danger-tint)] px-4 py-2.5 text-xs text-[var(--color-danger)]"
              >
                {bookmarkError}
              </div>
            ) : null}

            {children({
              announcements,
              upcomingAnnouncements,
              loading,
              error,
              reload,
              isAuthenticated,
              userLoading,
              profile,
              setProfile,
              preferences,
              setPreferences,
              bookmarks,
              bookmarksLoading,
              bookmarkError,
              savedIds,
              onToggleSave: handleToggleSave,
              onSelectAnnouncement: setSelectedItem,
              searchQuery,
            })}
          </main>

          <RightPanel
            announcements={isAuthenticated ? bookmarks : announcements}
            upcomingAnnouncements={upcomingAnnouncements}
            savedIds={savedIds}
            interests={panelInterests.length > 0 ? panelInterests : DEFAULT_INTERESTS}
            onSelectAnnouncement={setSelectedItem}
            open={rightPanelOpen}
            onCloseMobile={() => setRightPanelOpen(false)}
          />
        </div>
      </div>

      <AnnouncementDetailModal
        item={selectedItem}
        isSaved={selectedItem ? savedIds.includes(selectedItem.id) : false}
        onToggleSave={handleToggleSave}
        onClose={() => setSelectedItem(null)}
      />
    </div>
  );
}
