import type { LevelIndex } from "../api/types";

export const LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"] as const;

export const LEVEL_COLORS: Record<LevelIndex, string> = {
  0: "#2e9e5b",
  1: "#e0b400",
  2: "#f08a24",
  3: "#d62f2f",
  4: "#5b1a6e",
};

const RGB = Object.values(LEVEL_COLORS).map((hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)));

/** Smoothly interpolate the level palette for a fractional level 0..4. */
export function colorAt(value: number): [number, number, number] {
  const v = Math.min(4, Math.max(0, value));
  const i = Math.min(3, Math.floor(v));
  const f = v - i;
  const a = RGB[i];
  const b = RGB[i + 1];
  return [0, 1, 2].map((k) => Math.round(a[k] + (b[k] - a[k]) * f)) as [number, number, number];
}
