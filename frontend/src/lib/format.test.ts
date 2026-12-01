import { describe, expect, it } from "vitest";
import { colorAt } from "./risk";
import { defaultDeparture, formatDuration } from "./format";

describe("format", () => {
  it("formats durations", () => {
    expect(formatDuration(45 * 60)).toBe("45 min");
    expect(formatDuration(5 * 3600 + 7 * 60)).toBe("5 h 07 min");
  });
  it("default departure is the next whole hour", () => {
    expect(defaultDeparture(new Date(2026, 11, 2, 8, 20))).toBe("2026-12-02T09:00");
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
