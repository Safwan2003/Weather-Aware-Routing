import type { Checkpoint, LevelIndex, Route } from "../api/types";

/** Checkpoint closest to a mile marker. */
export function checkpointAt(route: Route, mile: number): Checkpoint {
  return route.checkpoints.reduce((best, cp) => (Math.abs(cp.mile - mile) < Math.abs(best.mile - mile) ? cp : best));
}

/** Position at a mile marker, interpolated between neighbouring checkpoints. */
export function positionAt(route: Route, mile: number): [number, number] {
  const cps = route.checkpoints;
  if (mile <= cps[0].mile) return [cps[0].lat, cps[0].lon];
  const last = cps[cps.length - 1];
  if (mile >= last.mile) return [last.lat, last.lon];
  const i = cps.findIndex((c) => c.mile > mile) - 1;
  const a = cps[i];
  const b = cps[i + 1];
  const f = (mile - a.mile) / (b.mile - a.mile || 1);
  return [a.lat + (b.lat - a.lat) * f, a.lon + (b.lon - a.lon) * f];
}

export function peaks(route: Route) {
  const max = (k: "wind_mph" | "rain_in_hr" | "snow_in_hr") => Math.max(...route.checkpoints.map((c) => c[k]));
  return { wind: max("wind_mph"), rain: max("rain_in_hr"), snow: max("snow_in_hr") };
}

export interface Status {
  word: string;
  tone: "clear" | "caution" | "severe" | "stop";
}

/** Headline status stamped on the verdict, from the worst level on the recommended route. */
export function statusFor(worst: LevelIndex): Status {
  if (worst <= 1) return { word: "Cleared", tone: "clear" };
  if (worst === 2) return { word: "Caution", tone: "caution" };
  if (worst === 3) return { word: "Severe", tone: "severe" };
  return { word: "No travel", tone: "stop" };
}
