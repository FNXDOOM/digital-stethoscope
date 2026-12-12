import { describe, it, expect } from "vitest";
import { cn, formatNumber, formatBytes, formatDuration } from "@/lib/utils";

describe("cn", () => {
  it("merges class names", () => {
    expect(cn("a", "b")).toBe("a b");
  });
  it("handles conditional classes", () => {
    expect(cn("a", false && "b", "c")).toBe("a c");
  });
  it("deduplicates tailwind classes", () => {
    const result = cn("px-2 py-1", "px-4");
    expect(result).toBe("py-1 px-4");
  });
});

describe("formatNumber", () => {
  it("formats integers", () => {
    expect(formatNumber(1000)).toBe("1,000");
  });
  it("respects decimals", () => {
    expect(formatNumber(1.5678, 2)).toBe("1.57");
  });
});

describe("formatBytes", () => {
  it("formats bytes", () => { expect(formatBytes(0)).toBe("0 B"); });
  it("formats KB", () => { expect(formatBytes(1024)).toBe("1 KB"); });
  it("formats MB", () => { expect(formatBytes(1048576)).toBe("1 MB"); });
});

describe("formatDuration", () => {
  it("formats seconds", () => { expect(formatDuration(5.3)).toBe("5.3s"); });
  it("formats minutes", () => { expect(formatDuration(90)).toBe("1m 30s"); });
});
