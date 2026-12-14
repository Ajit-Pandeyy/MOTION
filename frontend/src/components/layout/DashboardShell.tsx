import { useState, type ReactNode } from "react";
import { DEFAULT_INTERESTS, MOCK_ANNOUNCEMENTS } from "../../data/mockAnnouncements";
import type { AnnouncementItem } from "../../types/announcement";
import { AnnouncementDetailModal } from "../announcements/AnnouncementDetailModal";
import { RightPanel } from "./RightPanel";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

export interface DashboardShellContext {
  announcements: AnnouncementItem[];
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
  const [savedIds, setSavedIds] = useState<string[]>(["mock-ann-1", "mock-ann-3"]);
  const [selectedItem, setSelectedItem] = useState<AnnouncementItem | null>(null);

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
              announcements: MOCK_ANNOUNCEMENTS,
              savedIds,
              onToggleSave: handleToggleSave,
              onSelectAnnouncement: setSelectedItem,
              searchQuery,
            })}
          </main>

          <RightPanel
            announcements={MOCK_ANNOUNCEMENTS}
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
