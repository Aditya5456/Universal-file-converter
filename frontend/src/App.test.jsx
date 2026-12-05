import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

function mockFetch(routesImpl) {
  globalThis.fetch = vi.fn(async (url, init) => {
    const res = await routesImpl(String(url), init);
    return {
      ok: res.ok ?? true,
      status: res.status ?? 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => res.body
    };
  });
}

describe("Universal File Converter UI", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("shows backend unavailable recovery banner when health check fails", async () => {
    mockFetch(async () => ({
      ok: false,
      status: 503,
      body: { error: { message: "Backend offline" } }
    }));

    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend offline");
    expect(screen.getByRole("status", { name: /backend offline/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry connection/i })).toBeInTheDocument();
  });

  it("inspects uploaded files, renders backend format picker, runs job, and shows partial batch summary", async () => {
    mockFetch(async (url) => {
      if (url.startsWith("/api/health")) {
        return { body: { status: "ok", csrf_token: "tok-123", limits: { max_file_bytes: 104857600, max_files: 20 } } };
      }
      if (url.startsWith("/api/capabilities")) {
        return { body: { tools: { pillow: { available: true, version: "13.0.0" } }, warnings: [] } };
      }
      if (url.startsWith("/api/formats")) {
        return { body: { routes: [{ id: "image.png.jpg", category: "image", output_format: "jpg" }], categories: [] } };
      }
      if (url.startsWith("/api/settings")) {
        return { body: { theme: "light", output_retention_hours: 24 } };
      }
      if (url.startsWith("/api/inspect")) {
        return {
          body: {
            files: [
              {
                file_index: 0,
                display_name: "photo.png",
                size_bytes: 1200,
                supported: true,
                detected_format: "png",
                detail: "Verified PNG signature.",
                routes: [
                  {
                    id: "image.png.jpg",
                    category: "image",
                    input_format: "png",
                    output_format: "jpg",
                    label: "JPEG",
                    notes: "Converts to JPEG.",
                    options: [{ name: "quality", type: "integer", label: "Quality", default: 85, minimum: 1, maximum: 100 }]
                  }
                ],
                unavailable_routes: []
              },
              {
                file_index: 1,
                display_name: "bad.exe",
                size_bytes: 500,
                supported: false,
                detected_format: null,
                error: "Executable and script files are rejected for safety.",
                routes: [],
                unavailable_routes: []
              }
            ]
          }
        };
      }
      if (url.startsWith("/api/jobs")) {
        return {
          body: {
            job_id: "job1",
            status: "partial",
            counts: { queued: 0, validating: 0, processing: 0, completed: 1, failed: 1, cancelled: 0 },
            has_downloads: true,
            items: [
              {
                item_id: "i1",
                display_name: "photo.png",
                input_format: "png",
                output_format: "jpg",
                status: "completed",
                stage: "Completed",
                progress: 100,
                output_bytes: 800,
                output_filename: "photo.jpg",
                duration_ms: 42,
                download_url: "/api/jobs/job1/items/i1/download",
                preview_url: "/api/jobs/job1/items/i1/preview",
                can_retry: false
              },
              {
                item_id: "i2",
                display_name: "broken.png",
                input_format: "png",
                output_format: "jpg",
                status: "failed",
                stage: "Failed",
                error: { message: "Corrupt image" },
                can_retry: true
              }
            ]
          }
        };
      }
      return { body: {} };
    });

    render(<App />);
    await waitFor(() => expect(screen.getByRole("button", { name: "View system capabilities" })).toBeInTheDocument());

    const input = screen.getByTestId("file-input");
    const pngFile = new File(["png"], "photo.png", { type: "image/png" });
    const exeFile = new File(["mz"], "bad.exe", { type: "application/octet-stream" });
    fireEvent.change(input, { target: { files: [pngFile, exeFile] } });

    expect(await screen.findByText("photo.png")).toBeInTheDocument();
    expect(screen.getByText(/Executable and script files are rejected/i)).toBeInTheDocument();

    const convertBtn = screen.getByRole("button", { name: /Convert 1 file/i });
    fireEvent.click(convertBtn);

    expect(await screen.findByTestId("batch-summary")).toHaveTextContent("1 completed, 1 failed, 0 cancelled");
    expect(screen.getByRole("link", { name: /Download all \(ZIP\)/i })).toHaveAttribute(
      "href",
      "/api/jobs/job1/download-all"
    );
    expect(screen.getByRole("link", { name: /^Download$/i })).toHaveAttribute(
      "href",
      "/api/jobs/job1/items/i1/download"
    );
  });

  it("persists theme toggle in localStorage and data-theme", async () => {
    mockFetch(async (url) => {
      if (url.startsWith("/api/health")) return { body: { status: "ok", csrf_token: "t", limits: {} } };
      if (url.startsWith("/api/capabilities")) return { body: { tools: {}, warnings: [] } };
      if (url.startsWith("/api/formats")) return { body: { routes: [], categories: [] } };
      if (url.startsWith("/api/settings")) return { body: { theme: "light", output_retention_hours: 24 } };
      return { body: {} };
    });

    render(<App />);
    const themeBtn = await screen.findByRole("button", { name: /Theme:/i });
    fireEvent.click(themeBtn);
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("dark"));
    expect(localStorage.getItem("ufc-theme")).toBe("dark");
  });

  it("shows connection status and applies quick settings to staged conversion options", async () => {
    let submittedMetadata = null;
    mockFetch(async (url, init) => {
      if (url.startsWith("/api/health")) {
        return { body: { status: "ok", csrf_token: "token", limits: { max_file_bytes: 104857600, max_files: 20 } } };
      }
      if (url.startsWith("/api/capabilities")) return { body: { tools: { pillow: { available: true } }, warnings: [] } };
      if (url.startsWith("/api/formats")) return { body: { routes: [], categories: [] } };
      if (url.startsWith("/api/settings")) return { body: { theme: "light", output_retention_hours: 24 } };
      if (url.startsWith("/api/inspect")) {
        return {
          body: {
            files: [{
              file_index: 0,
              display_name: "photo.png",
              size_bytes: 100,
              supported: true,
              detected_format: "png",
              routes: [{
                id: "image.png.jpg",
                category: "image",
                input_format: "png",
                output_format: "jpg",
                label: "JPEG",
                options: [{ name: "quality", type: "integer", label: "Quality", default: 85, minimum: 1, maximum: 100 }]
              }]
            }]
          }
        };
      }
      if (url === "/api/jobs") {
        submittedMetadata = JSON.parse(init.body.get("metadata"));
        return { body: { job_id: "quick-settings-job", status: "queued", counts: {}, has_downloads: false, items: [] } };
      }
      return { body: {} };
    });

    render(<App />);

    expect(await screen.findByRole("status", { name: /backend ready/i })).toBeInTheDocument();
    const qualitySlider = await screen.findByRole("slider", { name: /default image quality/i });
    fireEvent.change(qualitySlider, { target: { value: "92" } });

    const input = screen.getByTestId("file-input");
    fireEvent.change(input, { target: { files: [new File(["png"], "photo.png", { type: "image/png" })] } });
    expect(await screen.findByText("photo.png")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Settings", exact: true }));
    expect(screen.getByLabelText("Quality")).toHaveValue(92);

    fireEvent.click(screen.getByRole("button", { name: /Convert 1 file/i }));
    await waitFor(() => expect(submittedMetadata).not.toBeNull());
    expect(submittedMetadata.targets[0].options.quality).toBe(92);
  });
});
