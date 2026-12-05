import { Check, Gauge, HardDrive, SlidersHorizontal } from "lucide-react";

export default function QuickSettingsPanel({ settings, onChange, enabledCount, isOnline }) {
  return (
    <aside className="quick-sidebar" aria-label="Quick conversion settings">
      <section className="card quick-settings-card">
        <div className="section-heading">
          <span className="section-icon"><SlidersHorizontal size={17} aria-hidden="true" /></span>
          <div>
            <h2>Quick settings</h2>
            <p>Defaults for new files and compatible items.</p>
          </div>
        </div>

        <div className="quick-setting-control">
          <div className="quick-setting-label">
            <label htmlFor="quick-quality">Image quality</label>
            <output htmlFor="quick-quality">{settings.quality}%</output>
          </div>
          <input
            id="quick-quality"
            type="range"
            min="1"
            max="100"
            value={settings.quality}
            onChange={(event) => onChange("quality", Number(event.target.value))}
            aria-label="Default image quality"
          />
          <span className="field-help">Higher quality creates larger files.</span>
        </div>

        <div className="quick-setting-control">
          <label htmlFor="quick-dpi">PDF render resolution</label>
          <div className="select-with-icon">
            <Gauge size={15} aria-hidden="true" />
            <select id="quick-dpi" value={settings.dpi} onChange={(event) => onChange("dpi", Number(event.target.value))}>
              {[72, 100, 150, 200].map((dpi) => <option key={dpi} value={dpi}>{dpi} DPI</option>)}
            </select>
          </div>
          <span className="field-help">Applied to routes that render PDF pages.</span>
        </div>

        <div className="settings-note">
          <Check size={15} aria-hidden="true" />
          <span>You can fine-tune options on each file.</span>
        </div>
      </section>

      <section className="card system-card" aria-label="Local system status">
        <div className="system-card-heading">
          <span className={`system-icon ${isOnline ? "system-icon-online" : ""}`}><HardDrive size={17} aria-hidden="true" /></span>
          <div>
            <h2>{isOnline ? "Ready on this device" : "Waiting for local server"}</h2>
            <p>{isOnline ? `${enabledCount} conversion routes available` : "Start the backend to inspect files."}</p>
          </div>
        </div>
        <div className="privacy-note">
          Files stay on this computer. No cloud uploads or telemetry.
        </div>
      </section>
    </aside>
  );
}
