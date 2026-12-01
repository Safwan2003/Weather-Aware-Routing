import type { AnalyzeRequest, AnalyzeResponse, DemoTrip, HeatmapRequest, HeatmapResponse, Place } from "./types";

const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") || "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error ?? `Request failed (${res.status})`);
  return body as T;
}

const post = <T>(path: string, data: unknown, signal?: AbortSignal) =>
  request<T>(path, { method: "POST", body: JSON.stringify(data), signal });

export const analyze = (req: AnalyzeRequest) => post<AnalyzeResponse>("/analyze", req);
export const fetchHeatmap = (req: HeatmapRequest) => post<HeatmapResponse>("/heatmap", req);
export const geocode = (q: string, signal?: AbortSignal) =>
  request<Place[]>(`/geocode?q=${encodeURIComponent(q)}`, { signal });
export const fetchDemo = () => request<DemoTrip>("/demo");
