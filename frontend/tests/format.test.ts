/**
 * Tests for display formats added in spec 2 (T020): return on spend and the period.
 */
import { describe, expect, it } from "vitest";

import { formatPeriod, formatReturnOnSpend } from "../src/format";

describe("formatReturnOnSpend", () => {
  it("shows dollars of booked revenue per $1, rounded only on display (FR-106, FR-120a)", () => {
    expect(formatReturnOnSpend(3.4094289)).toBe("$3.41 per $1");
  });

  it("shows zero return as $0.00 per $1", () => {
    expect(formatReturnOnSpend(0)).toBe("$0.00 per $1");
  });

  it("uses thousands separators for large returns", () => {
    expect(formatReturnOnSpend(1234.5)).toBe("$1,234.50 per $1");
  });
});

describe("formatPeriod", () => {
  it("formats start, end and day count", () => {
    expect(formatPeriod("2026-09-01", "2026-10-30", 60)).toBe("Sep 1, 2026 – Oct 30, 2026, 60 days");
  });
});

describe("formatPoints", () => {
  it("adds a sign and one decimal", async () => {
    const { formatPoints } = await import("../src/format");
    expect(formatPoints(12.345)).toBe("+12.3 pts");
    expect(formatPoints(-4)).toBe("−4.0 pts");
    expect(formatPoints(0)).toBe("0.0 pts");
  });
});

describe("formatByKind (spec 4 T012)", () => {
  it("formats each metric kind the way the other pages do", async () => {
    const { formatByKind } = await import("../src/format");
    expect(formatByKind(0.41234, "percent")).toBe("41.2%");
    expect(formatByKind(1234.5, "money")).toBe("$1,234.50");
    expect(formatByKind(5400, "count")).toBe("5,400");
    expect(formatByKind(314, "seconds")).toBe("5m 14s");
    expect(formatByKind(3.4094, "ratio")).toBe("$3.41 per $1");
  });

  it("shows a dash for a missing value", async () => {
    const { formatByKind } = await import("../src/format");
    expect(formatByKind(null, "money")).toBe("—");
  });
});
