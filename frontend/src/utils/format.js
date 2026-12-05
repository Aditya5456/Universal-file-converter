export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value >= 10 || unit === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[unit]}`;
}

export function formatDuration(ms) {
  if (!Number.isFinite(ms) || ms <= 0) return "-";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

export function formatTimestamp(epochSec) {
  if (!epochSec) return "-";
  return new Date(epochSec * 1000).toLocaleString();
}

export function groupRoutesByCategory(routes) {
  const groups = new Map();
  for (const route of routes || []) {
    if (!groups.has(route.category)) {
      groups.set(route.category, []);
    }
    groups.get(route.category).push(route);
  }
  return Array.from(groups.entries());
}
