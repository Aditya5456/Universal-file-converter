import { ArrowDownToLine, ShieldCheck } from "lucide-react";
import DropZone from "../upload/DropZone";
import FileItemCard from "./FileItemCard";
import JobQueue from "./JobQueue";
import QuickSettingsPanel from "./QuickSettingsPanel";

export default function ConvertWorkspace({
  health,
  backendError,
  onRetryConnection,
  onFilesSelected,
  inspecting,
  actionError,
  staged,
  convertibleItems,
  sharedTargets,
  onApplySharedTarget,
  submitting,
  onConvert,
  onClear,
  onChangeTarget,
  onChangeOption,
  onRemove,
  activeJob,
  onCancelJob,
  onRetryJob,
  onPreview,
  quickSettings,
  onQuickSettingChange,
  enabledCount
}) {
  return (
    <>
      <section className="hero hero-workspace">
        <div>
          <p className="eyebrow">Private by design · Processed on your device</p>
          <h1>Convert files, without the upload.</h1>
          <p>Choose files, review the detected format, and convert with tools available on this computer.</p>
        </div>
        <div className="hero-proof" aria-label="Local processing">
          <ShieldCheck size={18} aria-hidden="true" />
          <span>Local processing</span>
        </div>
      </section>

      {backendError && (
        <div className="banner banner-danger" role="alert">
          <span>{backendError}</span>
          <button type="button" className="btn btn-sm" onClick={onRetryConnection}>Retry connection</button>
        </div>
      )}

      <div className="workspace-grid">
        <div className="workspace-main">
          <DropZone onFilesSelected={onFilesSelected} disabled={Boolean(backendError) || inspecting} limits={health?.limits} />

          {inspecting && <div className="note-text inspecting-note" role="status">Inspecting file signatures…</div>}
          {actionError && <div className="banner banner-danger workspace-error" role="alert">{actionError}</div>}

          {staged.length > 0 && (
            <section aria-label="Selected files" className="staged-section">
              <div className="toolbar staged-toolbar">
                <div className="selection-summary">
                  <strong>{staged.length} selected</strong>
                  <span className="badge badge-accent">{convertibleItems.length} ready</span>
                </div>
                <div className="file-controls">
                  {staged.length > 1 && sharedTargets.length > 0 && (
                    <select
                      aria-label="Apply output format to compatible files"
                      defaultValue=""
                      onChange={(event) => {
                        onApplySharedTarget(event.target.value);
                        event.target.value = "";
                      }}
                    >
                      <option value="" disabled>Set format for compatible files…</option>
                      {sharedTargets.map(([format, count]) => (
                        <option key={format} value={format}>{format.toUpperCase()} ({count} compatible)</option>
                      ))}
                    </select>
                  )}
                  <button type="button" className="btn btn-sm" onClick={onClear}>Clear list</button>
                  <button type="button" className="btn btn-primary" disabled={convertibleItems.length === 0 || submitting} onClick={onConvert}>
                    <ArrowDownToLine size={15} aria-hidden="true" />
                    {submitting ? "Starting…" : `Convert ${convertibleItems.length} ${convertibleItems.length === 1 ? "file" : "files"}`}
                  </button>
                </div>
              </div>

              <div className="file-list">
                {staged.map((item) => (
                  <FileItemCard key={item.id} item={item} onChangeTarget={onChangeTarget} onChangeOption={onChangeOption} onRemove={onRemove} />
                ))}
              </div>
            </section>
          )}

          <JobQueue job={activeJob} onCancel={onCancelJob} onRetry={onRetryJob} onPreview={onPreview} />
        </div>

        <QuickSettingsPanel
          settings={quickSettings}
          onChange={onQuickSettingChange}
          enabledCount={enabledCount}
          isOnline={Boolean(health) && !backendError}
        />
      </div>
    </>
  );
}
