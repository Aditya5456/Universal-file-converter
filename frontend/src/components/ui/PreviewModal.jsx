import { X } from "lucide-react";

export default function PreviewModal({ preview, onClose }) {
  if (!preview) return null;
  const isPdf = preview.filename.toLowerCase().endsWith(".pdf");

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={`Preview ${preview.filename}`}>
      <div className="modal" style={{ maxWidth: "820px" }}>
        <div className="modal-header">
          <h2>Preview: {preview.filename}</h2>
          <button type="button" className="btn btn-sm" aria-label="Close preview" onClick={onClose}>
            <X size={14} aria-hidden="true" />
          </button>
        </div>
        {isPdf ? (
          <iframe
            src={preview.url}
            title={preview.filename}
            style={{ width: "100%", height: "65vh", border: "1px solid var(--border)", borderRadius: "8px" }}
          />
        ) : (
          <div style={{ textAlign: "center" }}>
            <img
              src={preview.url}
              alt={preview.filename}
              style={{ maxWidth: "100%", maxHeight: "65vh", borderRadius: "8px" }}
            />
          </div>
        )}
      </div>
    </div>
  );
}
