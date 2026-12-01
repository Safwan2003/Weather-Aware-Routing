# Implementation Plan

Inputs: [requirement.md](requirement.md), [research.md](research.md).

## 1. Architecture

```
Browser (React + Leaflet)
   │  GET  /api/geocode?q=            autocomplete
   │  POST /api/analyze               3 routes + checkpoints + risk + recommendation
   │  POST /api/heatmap               corridor risk matrix: points × 49 hours
   ▼
Django + DRF  ──►  Nominatim (geocode)
   │           ──►  OSRM      (routes, annotations)
   │           ──►  Open-Meteo (hourly wind / rain / snow, batched)
   ▼
Pure-Python domain core (no Django imports)
   risk · geometry · sampling · recommend · heatmap
```

**Layering rule:** views → `analysis` orchestrator → providers (I/O) + domain (pure). Only providers touch the network; only the domain decides risk. This keeps the 40 % "logic" part unit-testable without mocks.

## 2. Algorithms

### 2.1 Risk (per checkpoint)
1. Classify each of wind / rain / snow independently with threshold tables (lower bound inclusive).
2. `level = max(wind, rain, snow)`.
3. Load rules: wind ≥ 55 → No Travel; wind ≥ 45 and load > 30 000 → No Travel; wind ≥ 35 and load > 40 000 → at least Severe.
4. Record the **drivers** (which condition/rule produced the level) for the UI tooltip.

Levels: `LOW=0, MODERATE=1, HIGH=2, SEVERE=3, NO_TRAVEL=4`.

### 2.2 Checkpoints and ETA
- Route comes with cumulative distance/time arrays from OSRM annotations.
- Checkpoint miles: `0, k, 2k, …` and the destination (`k` ∈ {10, 25, 50}).
- ETA = departure + interpolated cumulative time at that mile (binary search + linear interpolation).
- Weather = hourly value at the nearest UTC hour to the ETA.
- Each checkpoint owns the miles up to the next checkpoint → `segment_miles`.

### 2.3 Route summary
`miles_by_level`, `severe_miles`, `high_miles`, `no_travel_miles`, `avg_risk` (mile-weighted), `distance`, `duration`, `arrival`.

### 2.4 Recommendation
Sort key (ascending, lexicographic):
`(no_travel_miles, severe_miles, high_miles, avg_risk, duration)`.
Risk values are compared after rounding to 0.01 to avoid float noise deciding the winner. The result includes human-readable `reasons` ("0 severe miles vs 14 on Route B").

### 2.5 Three routes
**Truck profile first**: Valhalla `costing=truck` (height, width, length, gross weight from the load) with `alternates=2`; on distance-cap or outage fall back to OSRM (car) and return a warning + `routing_profile: "car"`. If < 3 distinct,  add via-point routes (±12 % perpendicular at midpoint, then ±24 %); de-duplicate by geometry similarity and ≥2 % difference in distance. If still < 3, return what exists with a `warnings` entry (never fake data).

### 2.6 Heatmap
- Corridor sample points: every ~25 mi along all routes (deduped on a 0.1° grid) plus ±10 mi lateral offsets, capped at 90 points.
- One batched weather request → risk level for each of 49 hours from the departure hour.
- Response is a compact matrix; the frontend draws column *h* when the slider moves.

## 3. API contract

`POST /api/analyze`
```json
{ "origin": {"lat":41.88,"lon":-87.63,"label":"Chicago"} | "Chicago, IL",
  "destination": {...} | "St. Louis, MO",
  "departure": "2026-12-02T08:00:00-06:00",
  "load_lbs": 42000,
  "interval_miles": 25 }
```
→ `routes[]` (id, label, distance_miles, duration_s, arrival, geometry `[[lat,lon]]`, checkpoints[], summary, recommended, rank, reasons), `recommended_route_id`, `corridor_points`, `warnings[]`.

`POST /api/heatmap` `{points:[[lat,lon]], start:"ISO", load_lbs}` → `{start, hours:49, points:[{lat,lon,levels:[0..4 × 49]}]}`

`GET /api/geocode?q=` → `[{label, lat, lon}]`

Errors: `400` validation, `422` unroutable / forecast out of range, `502` upstream failure — all `{ "error": "message" }`.

## 4. Repository layout

```
Weather-Aware-Routing/
├── README.md                    architecture + diagrams + quickstart
├── docs/                        requirement.md · research.md · plan.md · assignment.pdf
├── backend/
│   ├── manage.py · requirements.txt · .env.example · render.yaml
│   ├── config/                  settings.py · urls.py · wsgi.py
│   └── trips/
│       ├── api/                 views.py · serializers.py · urls.py
│       ├── domain/              risk.py · geometry.py · sampling.py · recommend.py · heatmap.py · models.py
│       ├── providers/           routing.py · weather.py · geocoding.py
│       ├── analysis.py          orchestrator
│       └── tests/               test_risk · test_geometry · test_sampling · test_recommend · test_api
└── frontend/
    ├── package.json · vite.config.ts · vercel.json · .env.example
    └── src/
        ├── api/ (client.ts, types.ts)
        ├── components/ (TripForm, PlaceInput, MapView, RouteLayer, HeatmapLayer, RouteCard, CheckpointTable, ForecastSlider, Legend)
        ├── hooks/ (useAnalyze, useHeatmap, useGeocode)
        ├── lib/ (risk.ts, format.ts)
        ├── App.tsx · main.tsx · styles.css
```

## 5. Work breakdown

- [x] T1 Domain: `risk.py` + boundary tests (every threshold edge, each load rule)
- [x] T2 Domain: `geometry.py`, `sampling.py` + tests (interpolation, ETA monotonic, last checkpoint)
- [x] T3 Domain: `recommend.py` + tests (ordering, tie-break, no-travel blocker)
- [x] T4 Providers: OSRM (+via synthesis), Open-Meteo (batch + cache), Nominatim
- [x] T5 Orchestrator + DRF API + API tests with fake providers
- [x] T6 Domain: `heatmap.py` + endpoint
- [x] T7 Frontend scaffold, API client, types
- [x] T8 Trip form, route cards, checkpoint table
- [x] T9 Map: coloured routes, checkpoint markers/popups, heatmap + slider
- [x] T10 README with diagrams, deploy configs, live smoke test
- [x] T11 Git: init, commit, push

## 6. Definition of done

Unit tests green · `vite build` green · live smoke test of `/api/analyze` returns 3 routes for a real city pair · README renders diagrams on GitHub.

---

## 7. Plan review

Checked each PDF requirement and risk against the plan.

| Check | Result |
|-------|--------|
| F1 three routes — fails on OSRM's real behaviour (measured 1–2 routes)? | **Covered** by §2.5 via-point synthesis; honest warning if still < 3 |
| F2 10/25/50-mile sampling | **Covered** §2.2, selectable `interval_miles`, validated to those three values |
| F3 ETA-based forecast | **Covered** — true cumulative time from OSRM annotations, nearest UTC hour |
| F4 risk + load rules | **Covered** §2.1; all three load rules mapped, edges documented |
| F5 recommendation order | **Covered** §2.4; "No Travel" blocker is a documented assumption that does not contradict the stated order |
| F6 map shows routes, checkpoints, risk, ETAs, summaries | **Covered** T8/T9 |
| F7 heatmap + 0–48 h slider, smooth | **Covered** §2.6 precomputed matrix, no refetch while sliding |
| Hosting + Loom | **Gap (environment):** cannot be executed here → deploy configs ship in repo; handed to user |
| Over-engineering risk | Auth, DB, user accounts, truck-specific routing deliberately **out of scope** ("correctness over extra features") |
| Upstream failure handling | Timeouts + `502` mapping + UI error state — **covered** |
| Testability | Domain is pure; providers injectable → **covered** |

**Verdict: PASS.** One adjustment folded in during review: heatmap hours are measured from the departure hour rather than "now", because the checkpoints are evaluated at departure-relative ETAs and the slider should line up with the trip. Proceeding to implementation.
