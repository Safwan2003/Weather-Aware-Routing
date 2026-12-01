import { describe, expect, it } from "vitest";
import { colorAt } from "./risk";
import { defaultDeparture, departureBounds, formatDuration, isoToLocalInput } from "./format";

describe("format", () => {
  it("formats durations", () => {
    expect(formatDuration(45 * 60)).toBe("45 min");
    expect(formatDuration(5 * 3600 + 7 * 60)).toBe("5 h 07 min");
  });
  it("default departure is the next whole hour", () => {
    expect(defaultDeparture(new Date(2026, 11, 2, 8, 20))).toBe("2026-12-02T09:00");
  });
});

describe("departureBounds", () => {
  it("spans the current hour to 14 days ahead", () => {
    const b = departureBounds(new Date(2026, 11, 1, 10, 25));
    expect(b.min).toBe("2026-12-01T10:00");
    expect(b.max).toBe("2026-12-15T10:25");
  });
});

describe("isoToLocalInput", () => {
  it("round-trips through the browser's local time", () => {
    const d = new Date(2026, 11, 2, 17, 0);
    expect(isoToLocalInput(d.toISOString())).toBe("2026-12-02T17:00");
  });
});

describe("colorAt", () => {
  it("returns palette endpoints and blends between", () => {
    expect(colorAt(0)).toEqual([46, 158, 91]);
    expect(colorAt(4)).toEqual([154, 70, 192]);
    expect(colorAt(0.5)[0]).toBeGreaterThan(46);
    expect(colorAt(-3)).toEqual(colorAt(0));
  });
});
