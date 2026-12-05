import { ArrowLeftRight, Cpu, History, Moon, Settings, Sun } from "lucide-react";

export default function AppHeader({
  health,
  backendError,
  tab,
  onTabChange,
  enabledCount,
  theme,
  onCycleTheme,
  onOpenCapabilities,
  onOpenSettings
}) {
  const status = backendError ? "offline" : health ? "ready" : "checking";
  const statusLabel = {
    ready: "Backend ready",
    offline: "Backend offline",
    checking: "Connecting to backend"
  }[status];

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <ArrowLeftRight size={16} />
          </span>
          <span className="brand-copy">
            <span>Universal File Converter</span>
            <span className="brand-caption">LOCAL-FIRST WORKSPACE</span>
          </span>
        </div>

        <nav className="nav-tabs" aria-label="Primary navigation">
          <button type="button" className={`nav-tab ${tab === "convert" ? "active" : ""}`} onClick={() => onTabChange("convert")}>
            Convert
          </button>
          <button type="button" className={`nav-tab ${tab === "history" ? "active" : ""}`} onClick={() => onTabChange("history")}>
            <History size={15} aria-hidden="true" />
            History
          </button>
        </nav>

        <div className="topbar-actions">
          <div className={`connection-status connection-status-${status}`} role="status" aria-label={statusLabel} aria-live="polite">
            <span className="connection-dot" aria-hidden="true" />
            <span>{statusLabel}</span>
          </div>
          <button type="button" className="btn btn-sm capabilities-button" onClick={onOpenCapabilities} aria-label="View system capabilities">
            <Cpu size={14} aria-hidden="true" />
            <span>Tools</span>
            <span className="count-pill">{enabledCount}</span>
          </button>
          <button type="button" className="btn btn-sm icon-button" onClick={onCycleTheme} aria-label={`Theme: ${theme}. Click to switch`}>
            {theme === "dark" ? <Moon size={15} aria-hidden="true" /> : <Sun size={15} aria-hidden="true" />}
            <span className="desktop-action-label">{theme}</span>
          </button>
          <button type="button" className="btn btn-sm" onClick={onOpenSettings} aria-label="Open settings">
            <Settings size={14} aria-hidden="true" />
            <span className="desktop-action-label">Settings</span>
          </button>
        </div>
      </div>
    </header>
  );
}
