import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { RefreshCw, UploadCloud } from "lucide-react";
import { Link } from "react-router-dom";
import {
  disconnectMailConnection,
  enrichImportMedia,
  fetchGraphStatus,
  fetchImportBatch,
  fetchImportBatches,
  fetchMailConnections,
  retryImportBatch,
  triggerMailSync,
  uploadImportBatch,
  type ApiGraphConfigStatus,
  type ApiImportBatch,
  type ApiMailConnectionSummary,
  type ApiMediaEnrichResponse,
} from "../../api/admin";

export function AdminSourcesPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [authorizedConfirmed, setAuthorizedConfirmed] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [activeBatch, setActiveBatch] = useState<ApiImportBatch | null>(null);

  const [batches, setBatches] = useState<ApiImportBatch[]>([]);
  const [graphStatus, setGraphStatus] = useState<ApiGraphConfigStatus | null>(null);
  const [connections, setConnections] = useState<ApiMailConnectionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyConnId, setBusyConnId] = useState<string | null>(null);

  const enrichInputRef = useRef<HTMLInputElement | null>(null);
  const [enrichFiles, setEnrichFiles] = useState<File[]>([]);
  const [enriching, setEnriching] = useState(false);
  const [enrichError, setEnrichError] = useState<string | null>(null);
  const [enrichResult, setEnrichResult] = useState<ApiMediaEnrichResponse | null>(null);

  const loadAll = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    Promise.all([
      fetchImportBatches(controller.signal),
      fetchGraphStatus(controller.signal),
      fetchMailConnections(controller.signal),
    ])
      .then(([batchRows, status, conns]) => {
        setBatches(batchRows);
        setGraphStatus(status);
        setConnections(conns);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load source management data.");
        setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => loadAll(), [loadAll]);

  const handleFilesAdded = (fileList: FileList | null) => {
    if (!fileList) return;
    setUploadError(null);
    setSelectedFiles(Array.from(fileList));
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    handleFilesAdded(e.dataTransfer.files);
  };

  const handleImportSubmit = async () => {
    if (selectedFiles.length === 0) {
      setUploadError("Select one or more .eml or .msg files first.");
      return;
    }
    if (!authorizedConfirmed) {
      setUploadError("Confirm that these files contain authorized institutional announcements.");
      return;
    }
    setUploading(true);
    setUploadError(null);
    try {
      const batch = await uploadImportBatch(selectedFiles);
      setActiveBatch(batch);
      setSelectedFiles([]);
      setAuthorizedConfirmed(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
      loadAll();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Import upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleRefreshBatch = async (batchId: string) => {
    try {
      const updated = await fetchImportBatch(batchId);
      setActiveBatch(updated);
      loadAll();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to refresh batch status.");
    }
  };

  const handleRetryBatch = async (batchId: string) => {
    try {
      const updated = await retryImportBatch(batchId);
      setActiveBatch(updated);
      loadAll();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Retry failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-xl font-bold tracking-tight">Sources &amp; Email Ingestion</h2>
        <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
          Import authorized .eml and .msg announcements or manage institutional Microsoft Graph connections.
        </p>
      </div>

      {/* Section A: Manual Email Import */}
      <section className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5">
        <h3 className="font-display text-sm font-semibold">Manual Email Import</h3>
        <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
          Supported formats: .eml and .msg (up to 25 files per batch, 5 MB per file, 25 MB total). Imported messages are queued for extraction and require moderation before publication.
        </p>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          className={`mt-4 flex flex-col items-center justify-center rounded-[var(--radius-md)] border border-dashed p-6 text-center transition-colors ${
            dragOver
              ? "border-[var(--color-text-primary)] bg-[var(--color-bg-subtle)]"
              : "border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)]"
          }`}
        >
          <UploadCloud className="h-6 w-6 text-[var(--color-text-muted)]" />
          <p className="mt-2 text-xs font-medium">Drag and drop .eml or .msg files here</p>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".eml,.msg"
            aria-label="Select .eml or .msg files"
            onChange={(e) => handleFilesAdded(e.target.files)}
            className="mt-3 text-xs"
          />
          {selectedFiles.length > 0 && (
            <p className="mt-2 text-xs text-[var(--color-text-secondary)]">
              {selectedFiles.length} file(s) selected: {selectedFiles.map((f) => f.name).join(", ")}
            </p>
          )}
        </div>

        {uploadError && (
          <div role="alert" className="mt-3 rounded bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400">
            {uploadError}
          </div>
        )}

        <label className="mt-4 flex items-start gap-2 text-xs">
          <input
            type="checkbox"
            checked={authorizedConfirmed}
            onChange={(e) => setAuthorizedConfirmed(e.target.checked)}
            className="mt-0.5"
          />
          <span>I confirm these files contain authorized institutional communications for ABES moderation.</span>
        </label>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={uploading}
            onClick={() => void handleImportSubmit()}
            className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-2 text-xs font-medium text-[var(--color-bg-canvas)] disabled:opacity-50"
          >
            {uploading ? "Uploading batch..." : "Import Files"}
          </button>
          <Link
            to="/admin/moderation"
            className="text-xs font-medium text-[var(--color-text-secondary)] underline underline-offset-4"
          >
            Open Moderation Queue
          </Link>
        </div>
      </section>

      {/* Section B: Microsoft Outlook Integration */}
      <section className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-display text-sm font-semibold">Microsoft Outlook Integration</h3>
            <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
              Admin-only delegated Mail.Read connection for authorized institutional mailboxes.
            </p>
          </div>
          {graphStatus && (
            <span className="rounded-full border border-[var(--color-border-subtle)] px-2.5 py-0.5 text-[11px] font-medium">
              {graphStatus.configured ? "Entra Configured" : "Entra Unconfigured"}
            </span>
          )}
        </div>

        {graphStatus && !graphStatus.configured && (
          <p className="mt-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
            Microsoft Entra credentials are not configured yet (pending college IT approval). Use Manual Email Import above in the meantime.
          </p>
        )}

        {connections.length > 0 && (
          <div className="mt-4 space-y-2">
            {connections.map((c) => (
              <div
                key={c.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-3 text-xs"
              >
                <div>
                  <p className="font-medium">{c.mailbox_email}</p>
                  <p className="text-[11px] text-[var(--color-text-muted)]">
                    Status: {c.status} · Last sync: {c.last_synced_at ? new Date(c.last_synced_at).toLocaleString() : "Never"} ({c.last_sync_status})
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={busyConnId === c.id || c.status !== "connected"}
                    onClick={async () => {
                      setBusyConnId(c.id);
                      try {
                        await triggerMailSync(c.id);
                        loadAll();
                      } finally {
                        setBusyConnId(null);
                      }
                    }}
                    className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs disabled:opacity-40"
                  >
                    Sync Now
                  </button>
                  <button
                    type="button"
                    disabled={busyConnId === c.id || c.status !== "connected"}
                    onClick={async () => {
                      setBusyConnId(c.id);
                      try {
                        await disconnectMailConnection(c.id);
                        loadAll();
                      } finally {
                        setBusyConnId(null);
                      }
                    }}
                    className="rounded border border-red-500/40 px-2.5 py-1 text-xs text-red-600 dark:text-red-400 disabled:opacity-40"
                  >
                    Disconnect
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Section B2: Media Backfill for Existing Sources */}
      <section className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5">
        <h3 className="font-display text-sm font-semibold">Media Backfill (Enrich Existing Emails)</h3>
        <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
          Re-upload previously imported .msg or .eml files to extract posters for existing records without creating duplicate announcements.
        </p>

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <input
            ref={enrichInputRef}
            type="file"
            multiple
            accept=".eml,.msg"
            aria-label="Select .eml or .msg files for media backfill"
            onChange={(e) => {
              setEnrichError(null);
              setEnrichFiles(e.target.files ? Array.from(e.target.files) : []);
            }}
            className="text-xs text-[var(--color-text-secondary)] file:mr-3 file:rounded-[var(--radius-md)] file:border file:border-[var(--color-border-subtle)] file:bg-[var(--color-bg-canvas)] file:px-3 file:py-1.5 file:text-xs file:font-medium"
          />
          <button
            type="button"
            disabled={enriching || enrichFiles.length === 0}
            onClick={async () => {
              setEnriching(true);
              setEnrichError(null);
              try {
                const res = await enrichImportMedia(enrichFiles);
                setEnrichResult(res);
                setEnrichFiles([]);
                if (enrichInputRef.current) enrichInputRef.current.value = "";
              } catch (err) {
                setEnrichError(err instanceof Error ? err.message : "Media enrichment failed.");
              } finally {
                setEnriching(false);
              }
            }}
            className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3.5 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)] disabled:opacity-50"
          >
            {enriching ? "Enriching..." : "Extract Media for Existing Records"}
          </button>
        </div>

        {enrichError ? (
          <p role="alert" className="mt-2 text-xs text-red-600 dark:text-red-400">
            {enrichError}
          </p>
        ) : null}

        {enrichResult ? (
          <div className="mt-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-3 text-xs">
            <p className="font-medium">
              Enriched {enrichResult.enriched_count} of {enrichResult.submitted_count} files.
            </p>
            <ul className="mt-1.5 space-y-1 text-[11px] text-[var(--color-text-secondary)]">
              {enrichResult.results.map((r, i) => (
                <li key={`${r.filename}-${i}`}>
                  {r.filename}: {r.status} ({r.images_added} image{r.images_added === 1 ? "" : "s"}){r.detail ? ` — ${r.detail}` : ""}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      {/* Section C: Import History */}
      <section className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-sm font-semibold">Import History</h3>
          <button
            type="button"
            onClick={loadAll}
            className="inline-flex items-center gap-1 text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Refresh</span>
          </button>
        </div>

        {loading ? (
          <p className="mt-4 text-xs text-[var(--color-text-secondary)]">Loading import history...</p>
        ) : error ? (
          <p role="alert" className="mt-4 text-xs text-red-600 dark:text-red-400">
            {error}
          </p>
        ) : batches.length === 0 ? (
          <p className="mt-4 text-xs text-[var(--color-text-muted)]">No import batches recorded yet.</p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Created</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 pr-3 font-medium">Files</th>
                  <th className="py-2 pr-3 font-medium">Duplicates</th>
                  <th className="py-2 pr-3 font-medium">Filtered</th>
                  <th className="py-2 pr-3 font-medium">Candidates</th>
                  <th className="py-2 pr-3 font-medium">Failed</th>
                  <th className="py-2 text-right font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border-subtle)]">
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td className="py-2.5 pr-3 text-[var(--color-text-muted)]">
                      {new Date(b.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-3 font-medium">{b.status}</td>
                    <td className="py-2.5 pr-3">{b.submitted_count}</td>
                    <td className="py-2.5 pr-3">{b.duplicate_count}</td>
                    <td className="py-2.5 pr-3">{b.filtered_count}</td>
                    <td className="py-2.5 pr-3">{b.candidates_created_count}</td>
                    <td className="py-2.5 pr-3">{b.failed_count}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => void handleRefreshBatch(b.id)}
                        className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {activeBatch && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
          <div className="h-full w-full max-w-lg overflow-y-auto border-l border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-display text-lg font-bold">Import Batch Details</h3>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Status: {activeBatch.status} · Candidates created: {activeBatch.candidates_created_count}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveBatch(null)}
                className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs"
              >
                Close
              </button>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void handleRefreshBatch(activeBatch.id)}
                className="rounded border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs"
              >
                Refresh Status
              </button>
              {activeBatch.failed_count > 0 && (
                <button
                  type="button"
                  onClick={() => void handleRetryBatch(activeBatch.id)}
                  className="rounded bg-[var(--color-text-primary)] px-3 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)]"
                >
                  Retry Failed Jobs
                </button>
              )}
              <Link
                to="/admin/moderation"
                className="rounded border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium"
              >
                Review Candidates →
              </Link>
            </div>

            <ul className="mt-5 divide-y divide-[var(--color-border-subtle)] text-xs">
              {activeBatch.file_results.map((fr, idx) => (
                <li key={`${fr.filename}-${idx}`} className="py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{fr.filename}</span>
                    <span className="rounded border border-[var(--color-border-subtle)] px-2 py-0.5 text-[10px]">
                      {fr.status}
                    </span>
                  </div>
                  {fr.detail && <p className="mt-1 text-[11px] text-[var(--color-text-secondary)]">{fr.detail}</p>}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
