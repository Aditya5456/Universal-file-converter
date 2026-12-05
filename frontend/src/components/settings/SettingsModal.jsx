import { useState } from "react";
import { X } from "lucide-react";

export default function SettingsModal({ open, settings, onSave, onClose }) {
  const [theme, setTheme] = useState(settings?.theme || "system");
  const [retention, setRetention] = useState(settings?.output_retention_hours || 24);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await onSave({ theme, output_retention_hours: Number(retention) });
      onClose();
    } catch (err) {
      setError(err.message || "Could not save settings.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Application settings">
      <div className="modal" style={{ maxWidth: "460px" }}>
        <div className="modal-header">
          <h2>Settings</h2>
          <button type="button" className="btn btn-sm" aria-label="Close settings" onClick={onClose}>
            <X size={14} aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          <div className="field">
            <label htmlFor="setting-theme">Appearance theme</label>
            <select id="setting-theme" value={theme} onChange={(e) => setTheme(e.target.value)}>
              <option value="system">System default</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="setting-retention">Retain converted outputs (hours)</label>
            <input
              id="setting-retention"
              type="number"
              min={1}
              max={168}
              value={retention}
              onChange={(e) => setRetention(e.target.value)}
            />
            <span className="field-help">
              Files are stored locally only inside the app data directory and automatically purged after this window.
            </span>
          </div>

          {error && (
            <div className="note-text" style={{ color: "var(--danger)" }}>
              {error}
            </div>
          )}

          <div className="file-controls" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving..." : "Save settings"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
