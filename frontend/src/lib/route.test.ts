import { describe, expect, it } from "vitest";
import type { Checkpoint, Route } from "../api/types";
import { checkpointAt, peaks, positionAt, statusFor } from "./route";

const cp = (mile: number, lat: number, wind = 5): Checkpoint => ({
  index: 0, mile, lat, lon: -90, eta: "", segment_miles: 25, wind_mph: wind, rain_in_hr: 0, snow_in_hr: 0, level: 0, level_name: "Low", drivers: [],
});
const route = { checkpoints: [cp(0, 40), cp(25, 41), cp(50, 43, 30)] } as unknown as Route;

describe("route helpers", () => {
  it("finds the nearest checkpoint", () => {
    expect(checkpointAt(route, 12).mile).toBe(0);
    expect(checkpointAt(route, 14).mile).toBe(25);
  });
  it("interpolates position between checkpoints and clamps at the ends", () => {
    expect(positionAt(route, 12.5)[0]).toBeCloseTo(40.5);
    expect(positionAt(route, 37.5)[0]).toBeCloseTo(42);
    expect(positionAt(route, -5)[0]).toBe(40);
    expect(positionAt(route, 999)[0]).toBe(43);
  });
  it("reports peak conditions", () => {
    expect(peaks(route).wind).toBe(30);
  });
  it("maps worst level to a stamp", () => {
    expect(statusFor(0).tone).toBe("clear");
    expect(statusFor(2).tone).toBe("caution");
    expect(statusFor(3).tone).toBe("severe");
    expect(statusFor(4).word).toBe("No travel");
  });
});
