# Weather-Aware Truck Routing

React + Django app that generates **three truck-restricted route options**, samples the **weather at the truck's ETA** every 10/25/50 miles, scores each checkpoint with the Spotter risk and load rules, **recommends the safest route**, and shows a **0–48 h weather heatmap** along the trip corridor.

**Live app:** https://weather-aware-routing-five.vercel.app · **API health:** https://weather-routing-api-nine.vercel.app/api/health

## Live example with real weather risk

When the page opens, the form is pre-filled with a **live example**: the backend scans ten winter freight corridors, picks the one with the most weather risk in the next 48 hours, and suggests a departure time that drives the truck through it (`GET /api/demo`, cached for 20 minutes). Press **Find safest route** to see every feature working: risk stamp, a blocked fastest route, a safer recommendation, coloured ribbons and a lively heatmap. Edit any field and the example stops overriding your input. If the weather is calm everywhere it falls back to Los Angeles to Las Vegas.

The screenshots below show that example (Los Angeles to Las Vegas, 42,000 lb).

## Screenshots

### Desktop

| Light (default) | Dark |
|:---:|:---:|
| ![Desktop light](docs/screenshot-light.jpg) | ![Desktop dark](docs/screenshot-dark.jpg) |

### Mobile: map first, details one swipe away

| Light · collapsed | Light · expanded | Dark · collapsed | Dark · expanded |
|:---:|:---:|:---:|:---:|
| ![Mobile light collapsed](docs/mobile-light-peek.jpg) | ![Mobile light expanded](docs/mobile-light-full.jpg) | ![Mobile dark collapsed](docs/mobile-dark-peek.jpg) | ![Mobile dark expanded](docs/mobile-dark-full.jpg) |

## Interface

- **Light by default, dark on demand.** The toggle remembers the choice. The dark theme also darkens the basemap.
- **Glass panels over a full-screen map.** On desktop the sidebar floats over the map; on mobile the details live in a bottom sheet with three positions (collapsed, half, full). The map and the recommended route stay visible until you pull the sheet up.
- **Waybill trip form** that collapses to a one-line summary after searching.
- **Verdict panel:** "Take Route A", animated figures and a status stamp (Cleared / Caution / Severe / No travel).
- **Trip Strip:** risk ribbons for all three routes on one mile scale. Hover a ribbon and a truck drives that route on the map, with the ETA and weather at that mile.
- **Corridor forecast:** a 48-hour risk timeline above the slider shows when the corridor turns dangerous. Dragging the slider repaints from memory, with no network call.
- Route colours were validated for colour-blind separation, routes carry A/B/C letters, and animations respect `prefers-reduced-motion`.

## How it works

```mermaid
flowchart LR
    U([Driver]) -->|origin, destination,<br/>departure, load| FE[React + Leaflet]
    FE -->|POST /api/analyze| API[Django REST API]
    FE -->|POST /api/heatmap| API
    API --> G[Nominatim<br/>geocoding]
    API --> R[Valhalla truck routing<br/>OSRM fallback]
    API --> W[Open-Meteo<br/>hourly wind / rain / snow]
    API --> D{{Domain core<br/>risk · sampling · ranking}}
```

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant Router as Valhalla (truck) / OSRM
    participant Meteo as Open-Meteo
    UI->>API: analyze(origin, dest, departure, load, interval)
    API->>Router: truck alternatives (plus via-point routes when fewer than 3)
    Router-->>API: geometry + cumulative distance/time
    API->>API: checkpoints every k miles, ETA is departure plus time at that mile
    API->>Meteo: batched request for all checkpoints
    Meteo-->>API: hourly series
    API->>API: weather at ETA hour, then risk level, summary and rank
    API-->>UI: routes, checkpoints, recommendation
    UI->>API: heatmap(corridor points)
    API-->>UI: points by 49 hours risk matrix
    Note over UI: the slider only picks a column, so there is no network call while dragging
```

### Risk and recommendation

```mermaid
flowchart TD
    A[Checkpoint weather at ETA] --> B[Classify wind / rain / snow<br/>Low · Moderate · High · Severe · No Travel]
    B --> C[Take the worst]
    C --> D{Load rules}
    D -->|wind 55 mph or more| NT[No Travel]
    D -->|wind 45 to 54 mph and load over 30,000 lb| NT
    D -->|wind 35 to 44 mph and load over 40,000 lb| SV[at least Severe]
    D -->|otherwise| E[keep level]
```

Routes are ranked lexicographically: **No Travel miles** (hard blocker) → **fewest Severe miles** → **fewest High miles** → **lowest mile-weighted average risk** → **shortest time**. The winning card says why it won.

Threshold edges: lower bound inclusive; the *No Travel* column keeps the PDF's own operators (`≥55 mph`, `>1.00 in/hr`, `>3.0 in/hr`). All assumptions are listed in [docs/requirement.md](docs/requirement.md#8-ambiguities-and-the-decisions-taken).

## Repository layout

```
backend/                  Django + DRF (stateless, no database)
  config/                 settings, urls, wsgi
  api/[...all].py         Vercel entrypoint (exposes the WSGI app)
  trips/
    domain/               pure logic: risk · geometry · sampling · recommend · heatmap
    providers/            I/O: routing (Valhalla/OSRM) · weather (Open-Meteo) · geocoding (Nominatim)
    api/                  serializers · views · error handler
    analysis.py           orchestrator
    tests/                53 tests (threshold edges, ETA, ranking, polyline parsing, retry, rate limits, demo picker, API)
frontend/                 React 18 + TypeScript + Vite + Leaflet
  src/components/         TripForm · MapView · HeatLayer · TruckLayer · Verdict · TripStrip · ForecastSlider · …
  src/hooks/              useSheet (bottom sheet) · useCountUp · useDebounced
  src/lib/                risk colours · route helpers · formatting (9 tests)
docs/                     requirement.md · research.md · plan.md · audit.md · assignment.pdf · screenshots
```

## Run locally

```bash
# backend  (http://localhost:8000)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DJANGO_DEBUG=1 python manage.py runserver
DJANGO_DEBUG=1 python manage.py test          # 53 tests

# frontend (http://localhost:5173, proxies /api to :8000)
cd frontend && npm install && npm run dev
npm test && npm run build
```

No API keys are needed: Valhalla, OSRM, Open-Meteo and Nominatim are free public services.

## API

| Endpoint | Purpose |
|----------|---------|
| `POST /api/analyze` | `{origin, destination, departure, load_lbs, interval_miles}` → routes, checkpoints, summaries, recommendation, routing profile, corridor points |
| `POST /api/heatmap` | `{points, start, load_lbs}` → risk level (0–4) per point for 49 hours |
| `GET /api/geocode?q=` | Place autocomplete |
| `GET /api/demo` | A live example trip on the corridor with the most forecast weather risk |
| `GET /api/health` | Health check |

`origin`/`destination` accept `"Chicago, IL"` or `{lat, lon, label}`. Errors are `{ "error": "…" }` with 400 (validation), 422 (no route / forecast out of range / unknown place) or 502 (upstream failure).

## Design notes

- **Truck-aware routing.** Routes use Valhalla's `truck` costing (13′6″ × 8′6″ × 72′, gross weight = load + 33,000 lb tare), so low bridges and truck restrictions are respected. The public Valhalla server caps trips at 1,500 km; longer trips fall back to OSRM (car) and the UI shows a warning chip.
- **Always 3 routes.** Routers often return only 1–2 alternatives (measured), so extra routes are generated through via-points offset from the midpoint and de-duplicated by geometry. If fewer than 3 distinct routes exist, the UI shows a warning instead of inventing data.
- **True ETAs.** Checkpoint times come from the router's per-segment durations, not an average speed.
- **Batched weather.** All checkpoints (and the heatmap grid) go into a few Open-Meteo requests, de-duplicated on a 0.1° grid and cached for 15 min. Spot-check: the app's wind value at a checkpoint matched Open-Meteo queried directly for the same hour (7.2 mph).
- **Pure domain core.** All decisions live in `trips/domain` with no I/O, so they are unit-tested without mocks.

## Reliability and security

- CORS is pinned to the frontend origin and allowed hosts are restricted.
- Per-client rate limits: analyze 20/min, heatmap 30/min, geocode 60/min.
- Weather calls retry with exponential backoff; upstream errors reach the user as plain messages with a *Try again* button.
- Long trips widen the checkpoint spacing automatically (max 150 checkpoints per route) and say so.
- Overweight loads (gross over 80,000 lb) show a warning.
- CI runs the backend and frontend tests on every push (`.github/workflows/ci.yml`).

## Known limits

The full audit, with severity and recommended fixes, is in [docs/audit.md](docs/audit.md). The main ones:

- Weather requests retry with backoff and long trips use wider checkpoint spacing, but there is no persistent cache; the free public services are shared and best-effort.
- Rate limits are per server instance (they blunt bursts, not a global cap).
- Trips over ~930 mi use car routing (public Valhalla distance cap); self-host Valhalla (`VALHALLA_URL`) to remove the limit.
- ETAs are drive time only: no hours-of-service breaks, traffic or weather slow-downs.
- Times are shown in the browser's time zone, and forecasts reach ~15 days.

## Deploy

Both halves are deployed on Vercel: the frontend from `frontend/` and the Django API from `backend/` (`backend/api/[...all].py` exposes the WSGI app as a Python function). Set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` (or an exact-match `CORS_ALLOWED_ORIGIN_REGEXES`) on the API project, and `VITE_API_URL` on the frontend project. `backend/render.yaml` is an alternative for Render.
