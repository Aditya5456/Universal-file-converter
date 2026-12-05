/**
 * Local backend API client. All requests stay on the local origin/proxy and include the per-launch CSRF token.
 */

let csrfToken = "";

export function setCsrfToken(token) {
  csrfToken = token || "";
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const method = (options.method || "GET").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfToken) {
    headers.set("X-UFC-CSRF", csrfToken);
  }
  const response = await fetch(path, { ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json() : null;
  if (!response.ok) {
    const err = payload?.error;
    const error = new Error(err?.message || `Request failed (${response.status})`);
    error.code = err?.code || "HTTP_ERROR";
    error.details = err?.details || "";
    error.retryable = Boolean(err?.retryable);
    throw error;
  }
  return payload;
}

export async function fetchHealth() {
  const data = await request("/api/health");
  if (data?.csrf_token) {
    setCsrfToken(data.csrf_token);
  }
  return data;
}

export function fetchCapabilities(refresh = false) {
  return request(`/api/capabilities?refresh=${refresh ? "true" : "false"}`);
}

export function fetchFormats() {
  return request("/api/formats");
}

export function inspectFiles(files) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  return request("/api/inspect", { method: "POST", body: form });
}

export function createJob(items) {
  const form = new FormData();
  const targets = items.map((item, idx) => {
    form.append("files", item.file);
    return {
      file_index: idx,
      output_format: item.outputFormat,
      options: item.options || {}
    };
  });
  form.append("metadata", JSON.stringify({ targets }));
  return request("/api/jobs", { method: "POST", body: form });
}

export function fetchJob(jobId) {
  return request(`/api/jobs/${encodeURIComponent(jobId)}`);
}

export function cancelJob(jobId) {
  return request(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST" });
}

export function retryJob(jobId) {
  return request(`/api/jobs/${encodeURIComponent(jobId)}/retry`, { method: "POST" });
}

export function fetchHistory({ limit = 50, offset = 0, q = "", status = "" } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
    q,
    status
  });
  return request(`/api/history?${params.toString()}`);
}

export function deleteHistoryEntry(entryId) {
  return request(`/api/history/${encodeURIComponent(entryId)}`, { method: "DELETE" });
}

export function clearHistory(deleteOutputs = false) {
  return request(`/api/history?delete_outputs=${deleteOutputs ? "true" : "false"}`, { method: "DELETE" });
}

export function fetchSettings() {
  return request("/api/settings");
}

export function updateSettings(patch) {
  return request("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch)
  });
}

export function subscribeToJob(jobId, onUpdate, onError) {
  if (typeof WebSocket === "undefined") {
    return () => {};
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${window.location.host}/api/ws/jobs/${encodeURIComponent(jobId)}`);
  ws.onmessage = (event) => {
    try {
      onUpdate(JSON.parse(event.data));
    } catch {
      // Ignore malformed frame
    }
  };
  ws.onerror = () => {
    if (onError) onError();
  };
  return () => {
    if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
      ws.close();
    }
  };
}
