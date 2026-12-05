import { beforeEach, describe, expect, it } from "vitest";
import {
  applyQuickSettingsToItems,
  defaultsForRoute,
  DEFAULT_QUICK_SETTINGS,
  readQuickSettings,
  QUICK_SETTINGS_STORAGE_KEY
} from "./conversionOptions";

describe("conversion quick settings", () => {
  beforeEach(() => localStorage.clear());

  it("uses quick defaults only for options supported by the selected route", () => {
    const route = {
      output_format: "jpg",
      options: [
        { name: "quality", default: 85, minimum: 1, maximum: 100 },
        { name: "background_color", default: "#FFFFFF" }
      ]
    };

    expect(defaultsForRoute(route, { quality: 92, dpi: 200 })).toEqual({
      quality: 92,
      background_color: "#FFFFFF"
    });
  });

  it("updates only compatible staged options when a quick setting changes", () => {
    const image = {
      outputFormat: "jpg",
      options: { quality: 80, background_color: "#112233" },
      routes: [{ output_format: "jpg", options: [{ name: "quality" }] }]
    };
    const document = {
      outputFormat: "docx",
      options: { page_size: "letter" },
      routes: [{ output_format: "docx", options: [{ name: "page_size" }] }]
    };

    const updated = applyQuickSettingsToItems([image, document], { quality: 95, dpi: 150 });

    expect(updated[0].options).toEqual({ quality: 95, background_color: "#112233" });
    expect(updated[1]).toBe(document);
  });

  it("loads saved values and clamps them to supported ranges", () => {
    localStorage.setItem(QUICK_SETTINGS_STORAGE_KEY, JSON.stringify({ quality: 130, dpi: 20 }));

    expect(readQuickSettings()).toEqual({ quality: 100, dpi: 36 });
    expect(DEFAULT_QUICK_SETTINGS).toEqual({ quality: 88, dpi: 150 });
  });
});
