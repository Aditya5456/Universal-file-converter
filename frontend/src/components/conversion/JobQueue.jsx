import { CheckCircle2, Download, Eye, FolderArchive, RotateCcw, XCircle } from "lucide-react";
import { formatBytes, formatDuration } from "../../utils/format";

function StatusBadge({ status }) {
  if (status === "completed") {
    return (
      <span className="badge badge-success">
        <CheckCircle2 size={13} aria-hidden="true" />
        Completed
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="badge badge-danger">
        <XCircle size={13} aria-hidden="true" />
        Failed
      </span>
    );
  }
  if (status === "cancelled") {
    return <span className="badge badge-warning">Cancelled</span>;
  }
  if (status === "processing" || status === "validating") {
    return <span className="badge badge-accent">{status === "validating" ? "Validating" : "Processing"}</span>;
  }
  return <span className="badge">Queued</span>;
}

export default function JobQueue({ job, onCancel, onRetry, onPreview }) {
  if (!job) return null;
  const counts = job.counts || {};
  const active = ["queued", "processing"].includes(job.status);
  const done = !active;
  const hasRetriable = (job.items || []).some((item) => item.can_retry);

  return (
    <section aria-label="Conversion queue" style={{ marginTop: "24px" }}>
      <div className="toolbar">
        <div>
          <h2 style={{ margin: 0, fontSize: "1.1rem" }}>Conversion queue</h2>
          {done && (
            <div className="note-text" data-testid="batch-summary">
              {counts.completed || 0} completed, {counts.failed || 0} failed, {counts.cancelled || 0} cancelled
            </div>
          )}
        </div>
        <div className="file-controls">
          {active && (
            <button type="button" className="btn btn-sm btn-danger" onClick={() => onCancel(job.job_id)}>
              Cancel job
            </button>
          )}
          {done && hasRetriable && (
            <button type="button" className="btn btn-sm" onClick={() => onRetry(job.job_id)}>
              <RotateCcw size={14} aria-hidden="true" />
              Retry failed
            </button>
          )}
          {job.has_downloads && (
            <a className="btn btn-sm btn-primary" href={`/api/jobs/${job.job_id}/download-all`}>
              <FolderArchive size={14} aria-hidden="true" />
              Download all (ZIP)
            </a>
          )}
        </div>
      </div>

      <div className="file-list">
        {job.items.map((item) => {
          const running = ["queued", "validating", "processing"].includes(item.status);
          return (
            <div className="card" key={item.item_id} data-testid={`job-item-${item.item_id}`}>
              <div className="file-card-top">
                <div>
                  <div className="file-name">
                    {item.display_name}{" "}
                    <span className="note-text">
                      ({item.input_format.toUpperCase()} → {item.output_format.toUpperCase()})
                    </span>
                  </div>
                  <div className="file-sub">
                    {item.stage}
                    {item.output_bytes > 0 ? ` • ${formatBytes(item.output_bytes)}` : ""}
                    {item.duration_ms > 0 ? ` • ${formatDuration(item.duration_ms)}` : ""}
                  </div>
                </div>

                <div className="file-controls">
                  <StatusBadge status={item.status} />
                  {item.preview_url && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => onPreview({ url: item.preview_url, filename: item.output_filename })}
                    >
                      <Eye size={14} aria-hidden="true" />
                      Preview
                    </button>
                  )}
                  {item.download_url && (
                    <a className="btn btn-sm btn-primary" href={item.download_url}>
                      <Download size={14} aria-hidden="true" />
                      Download
                    </a>
                  )}
                </div>
              </div>

              {running && (
                <div style={{ marginTop: "10px" }}>
                  <div className="progress-track" role="progressbar" aria-valuenow={item.progress ?? undefined}>
                    <div
                      className={`progress-bar ${item.progress === null ? "indeterminate" : ""}`}
                      style={item.progress !== null ? { width: `${item.progress}%` } : undefined}
                    />
                  </div>
                </div>
              )}

              {item.warning && (
                <div className="note-text" style={{ marginTop: "8px", color: "var(--warning)" }}>
                  {item.warning}
                </div>
              )}

              {item.error?.message && (
                <div className="note-text" style={{ marginTop: "8px", color: "var(--danger)" }}>
                  {item.error.message}
                  {item.error.details ? ` (${item.error.details})` : ""}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
