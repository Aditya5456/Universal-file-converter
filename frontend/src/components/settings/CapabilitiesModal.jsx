import { RefreshCw, X } from "lucide-react";

export default function CapabilitiesModal({ open, capabilities, onRefresh, onClose, refreshing }) {
  if (!open) return null;
  const tools = capabilities?.tools || {};
  const entries = Object.entries(tools);

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="System conversion capabilities">
      <div className="modal">
        <div className="modal-header">
          <h2>Local conversion capabilities</h2>
          <div className="file-controls">
            <button type="button" className="btn btn-sm" onClick={onRefresh} disabled={refreshing}>
              <RefreshCw size={14} aria-hidden="true" />
              {refreshing ? "Checking..." : "Refresh"}
            </button>
            <button type="button" className="btn btn-sm" aria-label="Close capabilities" onClick={onClose}>
              <X size={14} aria-hidden="true" />
            </button>
          </div>
        </div>

        {capabilities?.warnings?.length > 0 && (
          <div className="banner banner-warning" style={{ flexDirection: "column", alignItems: "flex-start" }}>
            <strong>Optional tools not detected</strong>
            <ul style={{ margin: "4px 0 0", paddingLeft: "18px", fontSize: "0.85rem" }}>
              {capabilities.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="cap-grid">
          {entries.map(([name, info]) => (
            <div className="cap-item" key={name}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
                <strong>{name}</strong>
                <span className={`badge ${info.available ? "badge-success" : "badge-warning"}`}>
                  {info.available ? "Available" : "Missing"}
                </span>
              </div>
              {info.version && <div className="note-text" style={{ marginTop: "4px" }}>{info.version}</div>}
              {!info.available && info.detail && (
                <div className="note-text" style={{ marginTop: "4px" }}>{info.detail}</div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
