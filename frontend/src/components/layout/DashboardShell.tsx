import { useCallback, useEffect, useState, type ReactNode } from "react";
import { fetchAnnouncements, fetchUpcomingAnnouncements } from "../../api/announcements";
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
  const [rightPanelOpen, setRightPanelOpen] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [savedIds, setSavedIds] = useState<string[]>([]);
  const [selectedItem, setSelectedItem] = useState<AnnouncementItem | null>(null);

  const [announcements, setAnnouncements] = useState<AnnouncementItem[]>([]);
  const [upcomingAnnouncements, setUpcomingAnnouncements] = useState<AnnouncementItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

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

  const handleToggleSave = (id: string) => {
    setSavedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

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
            {children({
              announcements,
              upcomingAnnouncements,
              loading,
              error,
              reload,
              savedIds,
              onToggleSave: handleToggleSave,
              onSelectAnnouncement: setSelectedItem,
              searchQuery,
            })}
          </main>

          <RightPanel
            announcements={announcements}
            upcomingAnnouncements={upcomingAnnouncements}
            savedIds={savedIds}
            interests={DEFAULT_INTERESTS}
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
