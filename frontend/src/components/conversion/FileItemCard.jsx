import { useState } from "react";
import { AlertTriangle, FileText, SlidersHorizontal, X } from "lucide-react";
import { formatBytes, groupRoutesByCategory } from "../../utils/format";
import OptionFields from "./OptionFields";

export default function FileItemCard({ item, onChangeTarget, onChangeOption, onRemove }) {
  const [showOptions, setShowOptions] = useState(false);
  const selectedRoute = (item.routes || []).find((r) => r.output_format === item.outputFormat) || null;
  const grouped = groupRoutesByCategory(item.routes || []);
  const hasOptions = Boolean(selectedRoute?.options?.length);

  return (
    <div className="card file-card" data-testid={`staged-item-${item.id}`}>
      <div className="file-card-top">
        <div className="file-meta">
          <FileText size={20} aria-hidden="true" />
          <div>
            <div className="file-name">{item.displayName}</div>
            <div className="file-sub">
              {formatBytes(item.sizeBytes)}
              {item.detectedFormat ? ` • Detected: ${item.detectedFormat.toUpperCase()}` : ""}
              {item.detail ? ` — ${item.detail}` : ""}
            </div>
          </div>
        </div>

        <div className="file-controls">
          {item.supported && item.routes.length > 0 ? (
            <>
              <label htmlFor={`target-${item.id}`} className="note-text">
                Convert to
              </label>
              <select
                id={`target-${item.id}`}
                aria-label={`Output format for ${item.displayName}`}
                value={item.outputFormat}
                onChange={(e) => onChangeTarget(item.id, e.target.value)}
              >
                {grouped.map(([category, routes]) => (
                  <optgroup key={category} label={category.toUpperCase()}>
                    {routes.map((route) => (
                      <option key={route.id} value={route.output_format}>
                        {route.label} (.{route.output_format})
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </>
          ) : (
            <span className="badge badge-danger">
              <AlertTriangle size={13} aria-hidden="true" />
              Unsupported
            </span>
          )}

          {hasOptions && (
            <button
              type="button"
              className="btn btn-sm"
              aria-expanded={showOptions}
              onClick={() => setShowOptions((prev) => !prev)}
            >
              <SlidersHorizontal size={14} aria-hidden="true" />
              Settings
            </button>
          )}

          <button
            type="button"
            className="btn btn-sm"
            aria-label={`Remove ${item.displayName}`}
            onClick={() => onRemove(item.id)}
          >
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      </div>

      {!item.supported && item.error && (
        <div className="note-text" style={{ color: "var(--danger)" }}>
          {item.error}
        </div>
      )}

      {selectedRoute?.notes && <div className="note-text">{selectedRoute.notes}</div>}

      {item.unavailableRoutes?.length > 0 && (
        <div className="note-text">
          Unavailable on this system:{" "}
          {item.unavailableRoutes
            .slice(0, 3)
            .map((r) => `${r.output_format.toUpperCase()} (${r.reason})`)
            .join("; ")}
        </div>
      )}

      {showOptions && selectedRoute && (
        <OptionFields
          schema={selectedRoute.options}
          values={item.options}
          idPrefix={item.id}
          onChange={(name, value) => onChangeOption(item.id, name, value)}
        />
      )}
    </div>
  );
}
