import { Check, Eye, Image as ImageIcon, Star, X } from "lucide-react";
import { useState } from "react";
import type { ApiCandidateMediaItem } from "../../api/admin";
import { Badge } from "../ui/Badge";

interface MediaPickerSectionProps {
  items: ApiCandidateMediaItem[];
  selectedIds: string[];
  primaryId: string | null;
  onChange: (nextSelectedIds: string[], nextPrimaryId: string | null) => void;
  title?: string;
}

export function MediaPickerSection({
  items,
  selectedIds,
  primaryId,
  onChange,
  title = "Extracted Media",
}: MediaPickerSectionProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const toggleSelect = (mediaId: string) => {
    const isCurrentlySelected = selectedIds.includes(mediaId);
    if (isCurrentlySelected) {
      const nextSelected = selectedIds.filter((id) => id !== mediaId);
      const nextPrimary = primaryId === mediaId ? (nextSelected[0] ?? null) : primaryId;
      onChange(nextSelected, nextPrimary);
    } else {
      const nextSelected = [...selectedIds, mediaId];
      const nextPrimary = primaryId ?? mediaId;
      onChange(nextSelected, nextPrimary);
    }
  };

  const setPrimary = (mediaId: string) => {
    const nextSelected = selectedIds.includes(mediaId) ? selectedIds : [...selectedIds, mediaId];
    onChange(nextSelected, mediaId);
  };

  return (
    <div className="mt-4 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-3.5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <ImageIcon className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
          <p className="micro-label">{title}</p>
        </div>
        <span className="text-[11px] text-[var(--color-text-muted)]">
          {selectedIds.length} of {items.length} selected for publication
        </span>
      </div>

      {items.length === 0 ? (
        <p className="mt-2 text-xs text-[var(--color-text-muted)]">
          No eligible embedded or attached images found in the source email.
        </p>
      ) : (
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          {items.map((item) => {
            const isSelected = selectedIds.includes(item.media_asset_id);
            const isPrimary = isSelected && primaryId === item.media_asset_id;
            return (
              <div
                key={item.media_asset_id}
                className={`flex flex-col justify-between rounded-[var(--radius-md)] border p-2.5 transition-colors ${
                  isSelected
                    ? "border-[var(--color-accent)] bg-[var(--color-bg-elevated)]"
                    : "border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)]/60"
                }`}
              >
                <div>
                  <div className="relative overflow-hidden rounded-[var(--radius-sm)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-subtle)]">
                    <img
                      src={item.url}
                      alt={item.original_filename || "Extracted email media"}
                      className="h-28 w-full object-contain"
                    />
                    <button
                      type="button"
                      onClick={() => setPreviewUrl(item.url)}
                      aria-label={`Preview ${item.original_filename || "image"}`}
                      className="absolute right-1.5 top-1.5 inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)]/90 px-1.5 py-0.5 text-[10px] font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
                    >
                      <Eye className="h-3 w-3" aria-hidden="true" />
                      <span>Preview</span>
                    </button>
                  </div>

                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    {isPrimary ? <Badge tone="accent">Primary poster</Badge> : null}
                    {item.is_likely_non_content ? (
                      <Badge tone="warning">Likely logo/signature</Badge>
                    ) : null}
                  </div>

                  <p className="mt-1.5 truncate text-[11px] font-medium text-[var(--color-text-primary)]">
                    {item.original_filename || "embedded-image"}
                  </p>
                  <p className="text-[10px] text-[var(--color-text-muted)] tabular-nums">
                    {item.width && item.height ? `${item.width} × ${item.height} px` : "Dimensions unknown"} ·{" "}
                    {item.content_type.replace("image/", "").toUpperCase()}
                  </p>
                </div>

                <div className="mt-2.5 flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => toggleSelect(item.media_asset_id)}
                    aria-pressed={isSelected}
                    className={`inline-flex flex-1 items-center justify-center gap-1 rounded-[var(--radius-sm)] border px-2 py-1 text-[11px] font-medium transition-colors ${
                      isSelected
                        ? "border-[var(--color-accent)] bg-[var(--color-accent)] text-white"
                        : "border-[var(--color-border-subtle)] text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
                    }`}
                  >
                    <Check className="h-3 w-3" aria-hidden="true" />
                    <span>{isSelected ? "Selected" : "Select"}</span>
                  </button>

                  {isSelected && !isPrimary ? (
                    <button
                      type="button"
                      onClick={() => setPrimary(item.media_asset_id)}
                      className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-[var(--color-border-subtle)] px-2 py-1 text-[11px] font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    >
                      <Star className="h-3 w-3" aria-hidden="true" />
                      <span>Set primary</span>
                    </button>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {previewUrl ? (
        <div
          className="fixed inset-0 z-[70] flex items-center justify-center bg-black/80 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Full size media preview"
          onClick={() => setPreviewUrl(null)}
        >
          <button
            type="button"
            onClick={() => setPreviewUrl(null)}
            aria-label="Close media preview"
            className="absolute right-4 top-4 rounded-full bg-black/60 p-2 text-white hover:bg-black/80"
          >
            <X className="h-5 w-5" />
          </button>
          <img
            src={previewUrl}
            alt="Full size extracted media"
            onClick={(e) => e.stopPropagation()}
            className="max-h-[90vh] max-w-[92vw] rounded-[var(--radius-md)] object-contain shadow-2xl"
          />
        </div>
      ) : null}
    </div>
  );
}
