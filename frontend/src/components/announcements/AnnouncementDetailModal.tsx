import { Bookmark, Calendar, ExternalLink, Maximize2, MapPin, X } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchAnnouncementDetail } from "../../api/announcements";
import type { AnnouncementItem } from "../../types/announcement";
import { CATEGORY_META } from "../../types/announcement";
import { Badge } from "../ui/Badge";

interface AnnouncementDetailModalProps {
  item: AnnouncementItem | null;
  isSaved: boolean;
  onToggleSave: (id: string) => void;
  onClose: () => void;
}

export function AnnouncementDetailModal({
  item,
  isSaved,
  onToggleSave,
  onClose,
}: AnnouncementDetailModalProps) {
  const [detail, setDetail] = useState<AnnouncementItem | null>(item);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [activeMediaIndex, setActiveMediaIndex] = useState(0);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [imgErrorIds, setImgErrorIds] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!item) {
      setDetail(null);
      setActiveMediaIndex(0);
      setLightboxOpen(false);
      return;
    }
    setDetail(item);
    setActiveMediaIndex(0);
    setLightboxOpen(false);
    setImgErrorIds({});
    if (item.isMock) return;

    const controller = new AbortController();
    setLoadingDetail(true);
    fetchAnnouncementDetail(item.id, controller.signal)
      .then((fresh) => {
        setDetail(fresh);
        setLoadingDetail(false);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setLoadingDetail(false);
        }
      });

    return () => controller.abort();
  }, [item]);

  useEffect(() => {
    if (!item) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (lightboxOpen) {
          setLightboxOpen(false);
        } else {
          onClose();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [item, lightboxOpen, onClose]);

  if (!detail) return null;

  const catMeta = CATEGORY_META[detail.category];
  const mediaList = detail.media ?? [];
  const activeMedia = mediaList[activeMediaIndex] ?? mediaList[0] ?? null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="detail-modal-title"
    >
      <div className="motion-modal-enter max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6 shadow-[var(--shadow-elevated)]">
        <div className="flex items-start justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="pastel">{catMeta.label}</Badge>
            {detail.subcategory ? <Badge tone="neutral">{detail.subcategory}</Badge> : null}
            {loadingDetail ? <Badge tone="neutral">Refreshing…</Badge> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close announcement details"
            className="rounded-md p-1 text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <h2
          id="detail-modal-title"
          className="mt-4 text-lg font-semibold leading-snug text-[var(--color-text-primary)]"
        >
          {detail.title}
        </h2>
        <p className="mt-1 text-xs text-[var(--color-text-muted)]">
          Issued by {detail.organizer} · Published {detail.publishedAt}
        </p>

        <p className="mt-4 text-sm leading-relaxed text-[var(--color-text-secondary)]">
          {detail.description}
        </p>

        {activeMedia ? (
          <div className="mt-4 space-y-2.5">
            <div className="relative overflow-hidden rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
              {imgErrorIds[activeMedia.media_asset_id] ? (
                <div className="flex h-40 items-center justify-center text-xs text-[var(--color-text-muted)]">
                  Poster image could not be loaded.
                </div>
              ) : (
                <>
                  <img
                    src={activeMedia.url}
                    alt={`${detail.title} poster ${activeMediaIndex + 1}`}
                    onError={() =>
                      setImgErrorIds((prev) => ({
                        ...prev,
                        [activeMedia.media_asset_id]: true,
                      }))
                    }
                    className="mx-auto max-h-[380px] w-full object-contain"
                  />
                  <button
                    type="button"
                    onClick={() => setLightboxOpen(true)}
                    aria-label="View poster full size"
                    className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)]/90 px-2 py-1 text-[11px] font-medium text-[var(--color-text-primary)] backdrop-blur-sm hover:bg-[var(--color-bg-subtle)]"
                  >
                    <Maximize2 className="h-3 w-3" aria-hidden="true" />
                    <span>Full size</span>
                  </button>
                </>
              )}
            </div>

            {mediaList.length > 1 ? (
              <div className="flex flex-wrap gap-2" role="tablist" aria-label="Announcement posters">
                {mediaList.map((m, idx) => (
                  <button
                    key={m.media_asset_id}
                    type="button"
                    role="tab"
                    aria-selected={idx === activeMediaIndex}
                    aria-label={`View poster ${idx + 1}`}
                    onClick={() => setActiveMediaIndex(idx)}
                    className={`overflow-hidden rounded-[var(--radius-sm)] border p-0.5 transition-colors ${
                      idx === activeMediaIndex
                        ? "border-[var(--color-accent)] ring-1 ring-[var(--color-accent)]"
                        : "border-[var(--color-border-subtle)] opacity-75 hover:opacity-100"
                    }`}
                  >
                    <img
                      src={m.url}
                      alt=""
                      className="h-12 w-12 object-cover"
                    />
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}

        <dl className="mt-5 grid grid-cols-1 gap-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-4 text-xs sm:grid-cols-2">
          <div>
            <dt className="micro-label">Eligibility</dt>
            <dd className="mt-1 text-[var(--color-text-primary)]">
              {detail.eligibility || "Not specified"}
            </dd>
          </div>
          <div>
            <dt className="micro-label">Deadline</dt>
            <dd className="mt-1 inline-flex items-center gap-1 text-[var(--color-text-primary)] tabular-nums">
              <Calendar className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
              <span>{detail.deadlineLabel || "No deadline specified"}</span>
            </dd>
          </div>
          {detail.venue || detail.mode ? (
            <div>
              <dt className="micro-label">Venue / Mode</dt>
              <dd className="mt-1 inline-flex items-center gap-1 text-[var(--color-text-primary)]">
                <MapPin className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
                <span>{[detail.mode, detail.venue].filter(Boolean).join(" · ")}</span>
              </dd>
            </div>
          ) : null}
        </dl>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border-subtle)] pt-4">
          <button
            type="button"
            onClick={() => onToggleSave(detail.id)}
            className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
          >
            <Bookmark className="h-3.5 w-3.5" fill={isSaved ? "currentColor" : "none"} />
            <span>{isSaved ? "Saved" : "Save"}</span>
          </button>

          {detail.registrationUrl ? (
            <a
              href={detail.registrationUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-[var(--color-accent)] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)]"
            >
              <span>Open Link</span>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </div>

      {lightboxOpen && activeMedia ? (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/80 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Full size poster preview"
          onClick={() => setLightboxOpen(false)}
        >
          <button
            type="button"
            onClick={() => setLightboxOpen(false)}
            aria-label="Close full size poster"
            className="absolute right-4 top-4 rounded-full bg-black/60 p-2 text-white hover:bg-black/80"
          >
            <X className="h-5 w-5" />
          </button>
          <img
            src={activeMedia.url}
            alt={`${detail.title} full size poster`}
            onClick={(e) => e.stopPropagation()}
            className="max-h-[90vh] max-w-[92vw] rounded-[var(--radius-md)] object-contain shadow-2xl"
          />
        </div>
      ) : null}
    </div>
  );
}
