# Research

Goal: pick the cheapest, most reliable third-party services for routing, geocoding, weather and map rendering. Claims marked **(measured)** were tested against the live API on 2026-12-01.

## 1. Routing — 3 route options

| Option | Alternatives | Key | Truck profile | Verdict |
|--------|--------------|-----|---------------|---------|
| **Valhalla (FOSSGIS public)** | `alternates: 2` → up to 3 | none | **yes** — `costing: truck` with height/width/length/weight/axle load | **Chosen as primary** — the PDF is about trucks |
| **OSRM public demo** | `alternatives=3` | none | no (car) | **Fallback** — no distance cap |
| OpenRouteService | `alternative_routes` (max 3, limited to ~100 km on the public API) | required | yes (`driving-hgv`) | Poor fit: alternatives capped to short routes |
| GraphHopper / HERE | yes | required, paid beyond free tier | yes | Viable upgrade path via the provider interface |
| Mapbox / Google Directions | yes | required, paid | partial | Over-budget for an assessment |
| Valhalla | yes | none (self-host) | yes | Needs hosting a routing engine — explicitly not required |

**Truck routing (measured):** Valhalla `costing=truck` returned 3 routes for Chicago→St. Louis (297 / 312 / 314 mi, 2.1 s) and 1 for LA→Phoenix, with no key. The public server rejects trips over **1 500 km** (error 154), so those fall back to OSRM and the UI says so. Valhalla gives no per-vertex timing, so time is spread over each maneuver's length (maneuver `time` × share of shape distance).
Vehicle defaults: US 5-axle tractor-trailer, 13′6″ × 8′6″ × 72′; gross weight = load + 33 000 lb tare (env-configurable).

**Measured (OSRM):** OSRM returned `2, 1, 1, 1` routes for four US city pairs although `alternatives=3` was requested.
**Consequence:** a pure "ask for 3" strategy fails. Design decision → after the alternatives call, if fewer than 3 distinct routes exist, request extra routes through **via-points offset perpendicular to the straight line** at the midpoint (≈ ±12 % of trip length), then de-duplicate by geometry similarity (mean distance between resampled points) and distance/duration.

`annotations=distance,duration` returns a per-segment distance and duration array aligned with the geometry **(measured, 3 612 segments for a 297-mi route)**. This lets us compute the *true* cumulative time at each checkpoint rather than assuming constant speed.

Limits: the demo server is a shared best-effort service (fair use, no SLA). Mitigation: provider is behind an interface (`RoutingProvider`) and the base URL is an env var, so a self-hosted OSRM or paid provider can drop in.

## 2. Geocoding

| Option | Key | Notes |
|--------|-----|-------|
| **Nominatim (OSM)** | none | Requires identifying `User-Agent`, ≤1 req/s. Fine for 2 lookups per search. |
| Open-Meteo geocoding | none | City-level only, poor for addresses |
| Mapbox / Google | key | Paid |

**Chosen:** Nominatim, called from the Django backend (sets the `User-Agent`, caches results, avoids browser CORS/rate issues). The frontend gets debounced autocomplete via the same endpoint.

## 3. Weather

| Option | Key | Hourly forecast | Units | Multi-point |
|--------|-----|-----------------|-------|-------------|
| **Open-Meteo** | none (non-commercial) | up to 16 days | `wind_speed_unit=mph`, `precipitation_unit=inch` | comma-separated coordinates |
| OpenWeatherMap One Call | key, rate-limited | 48 h | mixed | one point per call |
| NWS (api.weather.gov) | none | 7 days | US only, grid lookup per point | one point per call (2 calls) |

**Chosen: Open-Meteo.**
- **Measured:** 150 locations × 72 hourly values in **one request, 2.4 s**. Routes need up to a few hundred checkpoints, so we batch (≤100 locations per request) instead of making N calls.
- Variables: `wind_speed_10m` (mph), `rain` + `showers` (in/h → "rain"), `snowfall` (in/h → "snow"). Verified unit labels: `mp/h`, `inch`.
- Wind: use sustained `wind_speed_10m` (not gusts) because the PDF thresholds say "wind"; gusts are shown in docs as a possible extension.
- Hourly data is time-indexed in UTC (`timezone=UTC`), so selecting the forecast hour for an ETA is a plain index lookup — no DST/timezone bugs.
- Limits: ~10 000 calls/day free tier; mitigated by batching plus an in-process cache keyed by `(lat 0.1°, lon 0.1°, hour)` and short TTL.
- Edge: forecast horizon ≈ 16 days → validate departure + trip duration and return `422` with a human-readable error.

## 4. Map and heatmap rendering

| Option | Notes |
|--------|-------|
| **Leaflet + react-leaflet + OSM tiles** | No token, light (~40 kB), canvas-friendly, huge plugin ecosystem |
| Mapbox GL / MapLibre | WebGL, smoother with huge data, needs a tile source/token |
| Google Maps | Key + billing |

**Chosen:** Leaflet. Heatmap via **`leaflet.heat`** (canvas, weights 0–1). Smoothness plan:
- Backend returns the heatmap as a compact matrix `points × 49 hours` of integer risk levels **once**; the slider only changes which column is drawn → **no network call while dragging**.
- Slider updates are throttled with `requestAnimationFrame`; the heat layer is mutated with `setLatLngs` + `redraw` instead of being re-created.
- Route polylines are coloured per-segment by risk but simplified (Douglas–Peucker, server side) to keep < ~1 500 vertices per route.

## 5. Stack decisions

| Layer | Choice | Why |
|-------|--------|-----|
| Backend | Django 5 + Django REST Framework | Required by the PDF; DRF serializers for input validation |
| Business logic | Pure Python modules, no Django imports | Unit-testable, the 40 % "logic" score lives here |
| Frontend | React 18 + TypeScript + Vite | Required React; Vite = fast dev/build; TS prevents shape bugs against the API |
| Data fetching | TanStack Query | Cache, loading/error state, cancel stale requests |
| Styling | Plain CSS variables | No dependency, easy to read |
| Tests | Django `TestCase` (risk, sampling, recommendation) + Vitest (frontend utils) | Fast, no extra infra |
| Hosting | Backend → Render (gunicorn + whitenoise), frontend → Vercel | Both have free tiers; config files included |

## 6. Risks and mitigations

| Risk | Mitigation |
|------|-----------|
| OSRM returns <3 routes | Via-point synthesis + dedupe (§1) |
| Public APIs rate-limit/slow | Batching, caching, timeouts, per-request error mapping to 502 with a message |
| Many checkpoints on long trips (10-mi on 3 000 mi = 300 × 3 routes) | Single batched weather call set, chunked; checkpoints decoupled from geometry size |
| Ambiguous threshold edges | Documented, centralised in one table-driven module with boundary tests |
| Heatmap janky while sliding | Precomputed matrix, no refetch, rAF throttle (§4) |
| Hosting/Loom cannot be produced from this environment | Deploy configs + a script outline provided; user performs the final deploy and recording |
