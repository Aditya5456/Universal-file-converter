export const QUICK_SETTINGS_STORAGE_KEY = "ufc-quick-settings";

export const DEFAULT_QUICK_SETTINGS = Object.freeze({
  quality: 88,
  dpi: 150
});

export function readQuickSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(QUICK_SETTINGS_STORAGE_KEY) || "{}");
    return {
      quality: clampInteger(saved.quality, 1, 100, DEFAULT_QUICK_SETTINGS.quality),
      dpi: clampInteger(saved.dpi, 36, 200, DEFAULT_QUICK_SETTINGS.dpi)
    };
  } catch {
    return { ...DEFAULT_QUICK_SETTINGS };
  }
}

export function defaultsForRoute(route, quickSettings = DEFAULT_QUICK_SETTINGS) {
  const options = {};
  for (const field of route?.options || []) {
    const preferred = quickSettings[field.name];
    options[field.name] = isWithinFieldRange(preferred, field) ? preferred : field.default;
  }
  return options;
}

export function applyQuickSettingsToItems(items, quickSettings) {
  return items.map((item) => {
    const route = item.routes?.find((candidate) => candidate.output_format === item.outputFormat);
    if (!route) return item;

    const supportedNames = new Set((route.options || []).map((field) => field.name));
    const updates = Object.fromEntries(
      Object.entries(quickSettings).filter(([name]) => supportedNames.has(name))
    );
    return Object.keys(updates).length
      ? { ...item, options: { ...item.options, ...updates } }
      : item;
  });
}

function isWithinFieldRange(value, field) {
  return Number.isInteger(value)
    && (field.minimum == null || value >= field.minimum)
    && (field.maximum == null || value <= field.maximum);
}

function clampInteger(value, minimum, maximum, fallback) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(maximum, Math.max(minimum, Math.round(parsed)));
}
