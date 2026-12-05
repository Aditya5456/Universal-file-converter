import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  cancelJob,
  createJob,
  fetchCapabilities,
  fetchFormats,
  fetchHealth,
  fetchJob,
  fetchSettings,
  inspectFiles,
  retryJob,
  subscribeToJob,
  updateSettings
} from "./services/api";
import AppHeader from "./components/layout/AppHeader";
import ConvertWorkspace from "./components/conversion/ConvertWorkspace";
import HistoryPanel from "./components/history/HistoryPanel";
import CapabilitiesModal from "./components/settings/CapabilitiesModal";
import SettingsModal from "./components/settings/SettingsModal";
import PreviewModal from "./components/ui/PreviewModal";
import {
  applyQuickSettingsToItems,
  defaultsForRoute,
  readQuickSettings,
  QUICK_SETTINGS_STORAGE_KEY
} from "./utils/conversionOptions";

const THEME_STORAGE_KEY = "ufc-theme";

function resolveTheme(preference) {
  if (preference === "light" || preference === "dark") return preference;
  if (typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches) {
    return "dark";
  }
  return "light";
}

export default function App() {
  const [tab, setTab] = useState("convert");
  const [health, setHealth] = useState(null);
  const [backendError, setBackendError] = useState("");
  const [capabilities, setCapabilities] = useState(null);
  const [catalog, setCatalog] = useState({ routes: [], categories: [] });
  const [userSettings, setUserSettings] = useState(() => {
    const saved = typeof localStorage !== "undefined" ? localStorage.getItem(THEME_STORAGE_KEY) : null;
    return { theme: saved || "system", output_retention_hours: 24 };
  });

  const [staged, setStaged] = useState([]);
  const [quickSettings, setQuickSettings] = useState(readQuickSettings);
  const [inspecting, setInspecting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState("");
  const [activeJob, setActiveJob] = useState(null);
  const [preview, setPreview] = useState(null);
  const [capsOpen, setCapsOpen] = useState(false);
  const [refreshingCaps, setRefreshingCaps] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const unsubRef = useRef(null);

  useEffect(() => {
    const applied = resolveTheme(userSettings.theme);
    document.documentElement.dataset.theme = applied;
    try {
      localStorage.setItem(THEME_STORAGE_KEY, userSettings.theme);
    } catch {
      // Ignore storage failures
    }
  }, [userSettings.theme]);

  const bootstrap = useCallback(async () => {
    setBackendError("");
    try {
      const h = await fetchHealth();
      setHealth(h);
      const [caps, fmts, cfg] = await Promise.all([
        fetchCapabilities(false),
        fetchFormats(),
        fetchSettings()
      ]);
      setCapabilities(caps);
      setCatalog(fmts);
      setUserSettings((prev) => ({ ...prev, ...cfg }));
    } catch (err) {
      setBackendError(
        err.message || "Local conversion backend is unreachable. Start the local server and click Retry."
      );
    }
  }, []);

  useEffect(() => {
    bootstrap();
    return () => {
      if (unsubRef.current) unsubRef.current();
    };
  }, [bootstrap]);

  useEffect(() => {
    if (!activeJob?.job_id) return;
    const terminal = ["completed", "failed", "cancelled", "partial"].includes(activeJob.status);
    if (terminal) {
      if (unsubRef.current) {
        unsubRef.current();
        unsubRef.current = null;
      }
      return;
    }
    if (unsubRef.current) unsubRef.current();
    unsubRef.current = subscribeToJob(activeJob.job_id, (updated) => setActiveJob(updated));
    const poll = setInterval(async () => {
      try {
        const latest = await fetchJob(activeJob.job_id);
        setActiveJob(latest);
      } catch {
        // Ignore transient poll errors
      }
    }, 1500);
    return () => {
      clearInterval(poll);
      if (unsubRef.current) {
        unsubRef.current();
        unsubRef.current = null;
      }
    };
  }, [activeJob?.job_id, activeJob?.status]);

  async function handleFilesSelected(files) {
    setActionError("");
    setInspecting(true);
    try {
      const data = await inspectFiles(files);
      const inspected = data.files || [];
      const nextItems = inspected.map((info, idx) => {
        const defaultRoute = info.routes?.[0] || null;
        return {
          id: `${Date.now()}-${idx}-${Math.random().toString(16).slice(2, 8)}`,
          file: files[info.file_index ?? idx],
          displayName: info.display_name,
          sizeBytes: info.size_bytes,
          supported: Boolean(info.supported),
          detectedFormat: info.detected_format,
          detail: info.detail,
          error: info.error,
          routes: info.routes || [],
          unavailableRoutes: info.unavailable_routes || [],
          outputFormat: defaultRoute ? defaultRoute.output_format : "",
          options: defaultsForRoute(defaultRoute, quickSettings)
        };
      });
      setStaged((prev) => [...prev, ...nextItems]);
    } catch (err) {
      setActionError(err.message || "Could not inspect selected files.");
    } finally {
      setInspecting(false);
    }
  }

  function handleChangeTarget(itemId, outputFormat) {
    setStaged((prev) =>
      prev.map((item) => {
        if (item.id !== itemId) return item;
        const route = item.routes.find((r) => r.output_format === outputFormat);
        return {
          ...item,
          outputFormat,
          options: defaultsForRoute(route, quickSettings)
        };
      })
    );
  }

  function handleChangeOption(itemId, name, value) {
    setStaged((prev) =>
      prev.map((item) => {
        if (item.id !== itemId) return item;
        return {
          ...item,
          options: { ...item.options, [name]: value }
        };
      })
    );
  }

  function handleRemoveItem(itemId) {
    setStaged((prev) => prev.filter((item) => item.id !== itemId));
  }

  const convertibleItems = useMemo(
    () => staged.filter((item) => item.supported && item.outputFormat),
    [staged]
  );

  const sharedTargets = useMemo(() => {
    const counts = new Map();
    for (const item of staged) {
      if (!item.supported) continue;
      for (const route of item.routes) {
        counts.set(route.output_format, (counts.get(route.output_format) || 0) + 1);
      }
    }
    return Array.from(counts.entries());
  }, [staged]);

  function applySharedTarget(targetFmt) {
    if (!targetFmt) return;
    setStaged((prev) =>
      prev.map((item) => {
        const route = item.routes?.find((r) => r.output_format === targetFmt);
        if (!route) return item;
        return {
          ...item,
          outputFormat: targetFmt,
          options: defaultsForRoute(route, quickSettings)
        };
      })
    );
  }

  function handleQuickSettingChange(name, value) {
    const updated = { ...quickSettings, [name]: value };
    setQuickSettings(updated);
    setStaged((prev) => applyQuickSettingsToItems(prev, updated));
    try {
      localStorage.setItem(QUICK_SETTINGS_STORAGE_KEY, JSON.stringify(updated));
    } catch {
      // Settings remain active for this session when storage is unavailable.
    }
  }

  async function handleStartConversion() {
    if (convertibleItems.length === 0) return;
    setActionError("");
    setSubmitting(true);
    try {
      const job = await createJob(convertibleItems);
      setActiveJob(job);
    } catch (err) {
      setActionError(err.message || "Could not start conversion.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCancelJob(jobId) {
    try {
      const updated = await cancelJob(jobId);
      setActiveJob(updated);
    } catch (err) {
      setActionError(err.message || "Could not cancel job.");
    }
  }

  async function handleRetryJob(jobId) {
    try {
      const updated = await retryJob(jobId);
      setActiveJob(updated);
    } catch (err) {
      setActionError(err.message || "Could not retry job.");
    }
  }

  async function handleRefreshCaps() {
    setRefreshingCaps(true);
    try {
      const [caps, fmts] = await Promise.all([fetchCapabilities(true), fetchFormats()]);
      setCapabilities(caps);
      setCatalog(fmts);
    } finally {
      setRefreshingCaps(false);
    }
  }

  async function handleSaveSettings(patch) {
    const updated = await updateSettings(patch);
    setUserSettings((prev) => ({ ...prev, ...updated }));
  }

  function cycleTheme() {
    const next = userSettings.theme === "light" ? "dark" : userSettings.theme === "dark" ? "system" : "light";
    setUserSettings((prev) => ({ ...prev, theme: next }));
    updateSettings({ theme: next }).catch(() => {});
  }

  const enabledCount = catalog?.routes?.length || 0;

  return (
    <div className="app-shell">
      <AppHeader
        health={health}
        backendError={backendError}
        tab={tab}
        onTabChange={setTab}
        enabledCount={enabledCount}
        theme={userSettings.theme}
        onCycleTheme={cycleTheme}
        onOpenCapabilities={() => setCapsOpen(true)}
        onOpenSettings={() => setSettingsOpen(true)}
      />

      <main className="main-content">
        {tab === "convert" ? (
          <ConvertWorkspace
            health={health}
            backendError={backendError}
            onRetryConnection={bootstrap}
            onFilesSelected={handleFilesSelected}
            inspecting={inspecting}
            actionError={actionError}
            staged={staged}
            convertibleItems={convertibleItems}
            sharedTargets={sharedTargets}
            onApplySharedTarget={applySharedTarget}
            submitting={submitting}
            onConvert={handleStartConversion}
            onClear={() => setStaged([])}
            onChangeTarget={handleChangeTarget}
            onChangeOption={handleChangeOption}
            onRemove={handleRemoveItem}
            activeJob={activeJob}
            onCancelJob={handleCancelJob}
            onRetryJob={handleRetryJob}
            onPreview={setPreview}
            quickSettings={quickSettings}
            onQuickSettingChange={handleQuickSettingChange}
            enabledCount={enabledCount}
          />
        ) : (
          <>
            {backendError && <div className="banner banner-danger" role="alert">{backendError}</div>}
            <HistoryPanel />
          </>
        )}
      </main>

      <footer className="footer-note">
        Local-only processing on 127.0.0.1 • No telemetry or cloud uploads • Outputs expire after{" "}
        {userSettings.output_retention_hours || 24}h
      </footer>

      <CapabilitiesModal
        open={capsOpen}
        capabilities={capabilities}
        refreshing={refreshingCaps}
        onRefresh={handleRefreshCaps}
        onClose={() => setCapsOpen(false)}
      />

      <SettingsModal
        open={settingsOpen}
        settings={userSettings}
        onSave={handleSaveSettings}
        onClose={() => setSettingsOpen(false)}
      />

      <PreviewModal preview={preview} onClose={() => setPreview(null)} />
    </div>
  );
}
