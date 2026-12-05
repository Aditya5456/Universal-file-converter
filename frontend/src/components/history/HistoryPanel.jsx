import { useEffect, useState } from "react";
import { Download, Trash2 } from "lucide-react";
import { clearHistory, deleteHistoryEntry, fetchHistory } from "../../services/api";
import { formatBytes, formatDuration, formatTimestamp } from "../../utils/format";

export default function HistoryPanel() {
  const [items, setItems] = useState([]);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load(qVal = query, statusVal = status) {
    setLoading(true);
    setError("");
    try {
      const data = await fetchHistory({ q: qVal, status: statusVal });
      setItems(data.items || []);
    } catch (err) {
      setError(err.message || "Could not load history.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleDelete(entryId) {
    try {
      await deleteHistoryEntry(entryId);
      setItems((prev) => prev.filter((item) => item.id !== entryId));
    } catch (err) {
      setError(err.message || "Could not delete entry.");
    }
  }

  async function handleClear(deleteOutputs) {
    try {
      await clearHistory(deleteOutputs);
      setItems([]);
    } catch (err) {
      setError(err.message || "Could not clear history.");
    }
  }

  return (
    <section aria-label="Conversion history">
      <div className="toolbar">
        <div className="file-controls">
          <input
            type="search"
            aria-label="Search history"
            placeholder="Search filename or format..."
            value={query}
            onChange={(e) => {
              const next = e.target.value;
              setQuery(next);
              load(next, status);
            }}
          />
          <select
            aria-label="Filter history status"
            value={status}
            onChange={(e) => {
              const next = e.target.value;
              setStatus(next);
              load(query, next);
            }}
          >
            <option value="">All statuses</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
        {items.length > 0 && (
          <div className="file-controls">
            <button type="button" className="btn btn-sm" onClick={() => handleClear(false)}>
              Clear metadata
            </button>
            <button type="button" className="btn btn-sm btn-danger" onClick={() => handleClear(true)}>
              Clear history &amp; files
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="banner banner-danger" role="alert">
          <span>{error}</span>
        </div>
      )}

      <div className="card">
        {loading ? (
          <div className="empty-box">Loading history...</div>
        ) : items.length === 0 ? (
          <div className="empty-box">
            No conversion history yet. Metadata (never file contents) is stored locally after conversions finish.
          </div>
        ) : (
          <table className="history-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Conversion</th>
                <th>Sizes</th>
                <th>Duration</th>
                <th>Status</th>
                <th>When</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((entry) => (
                <tr key={entry.id}>
                  <td>{entry.display_name}</td>
                  <td>
                    {entry.input_format.toUpperCase()} → {entry.output_format.toUpperCase()}
                  </td>
                  <td>
                    {formatBytes(entry.input_bytes)}
                    {entry.output_bytes > 0 ? ` → ${formatBytes(entry.output_bytes)}` : ""}
                  </td>
                  <td>{formatDuration(entry.duration_ms)}</td>
                  <td>
                    <span
                      className={`badge ${
                        entry.status === "completed"
                          ? "badge-success"
                          : entry.status === "failed"
                            ? "badge-danger"
                            : "badge-warning"
                      }`}
                    >
                      {entry.status}
                    </span>
                  </td>
                  <td>{formatTimestamp(entry.created_at)}</td>
                  <td>
                    <div className="file-controls">
                      {entry.output_available ? (
                        <a
                          className="btn btn-sm"
                          href={`/api/jobs/${entry.job_id}/items/${entry.item_id}/download`}
                        >
                          <Download size={13} aria-hidden="true" />
                          Download
                        </a>
                      ) : entry.status === "completed" ? (
                        <span className="note-text">Output expired</span>
                      ) : null}
                      <button
                        type="button"
                        className="btn btn-sm"
                        aria-label={`Delete history entry ${entry.display_name}`}
                        onClick={() => handleDelete(entry.id)}
                      >
                        <Trash2 size={13} aria-hidden="true" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
