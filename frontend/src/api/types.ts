export interface Place {
  lat: number;
  lon: number;
  label: string;
}

export type LevelIndex = 0 | 1 | 2 | 3 | 4;

export interface Checkpoint {
  index: number;
  mile: number;
  lat: number;
  lon: number;
  eta: string;
  segment_miles: number;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  level: LevelIndex;
  level_name: string;
  drivers: string[];
}

export interface Route {
  id: string;
  name: string;
  rank: number;
  recommended: boolean;
  reasons: string[];
  distance_miles: number;
  duration_s: number;
  arrival: string;
  geometry: [number, number][];
  summary: {
    miles_by_level: Record<string, number>;
    avg_risk: number;
    worst_level: LevelIndex;
  };
  checkpoints: Checkpoint[];
}

export interface AnalyzeRequest {
  origin: Place | string;
  destination: Place | string;
  departure: string;
  load_lbs: number;
  interval_miles: 10 | 25 | 50;
}

export interface AnalyzeResponse {
  origin: Place;
  destination: Place;
  departure: string;
  load_lbs: number;
  interval_miles: number;
  requested_interval_miles: number;
  levels: string[];
  routes: Route[];
  recommended_route_id: string;
  corridor_points: [number, number][];
  warnings: string[];
  routing_profile: "truck" | "car";
  truck: { height_m: number; width_m: number; length_m: number; gross_lbs: number };
}

export interface HeatmapRequest {
  points: [number, number][];
  start: string;
  load_lbs: number;
}

export interface HeatmapResponse {
  start: string;
  hours: number;
  points: { lat: number; lon: number; levels: LevelIndex[] }[];
}

export interface DemoTrip {
  origin: string;
  destination: string;
  departure: string | null;
  load_lbs: number;
  peak_level: string;
  risky_hours: number;
  note: string;
}
