# Weather-Aware Truck Routing

React + Django app that generates **three route options**, samples the **weather at the truck's ETA** every 10/25/50 miles, scores each checkpoint with the Spotter risk and load rules, **recommends the safest route**, and shows a **0–48 h weather heatmap** along the trip corridor.

**Live app:** https://weather-aware-routing-five.vercel.app · **API:** https://weather-routing-api-nine.vercel.app/api/health

![App screenshot](docs/screenshot.jpg)

## Interface

- **Night-dispatch look** with a dark map (and a light theme toggle), road-sign location labels and industrial display type.
- **Waybill trip form** that collapses to a one-line summary after searching.
- **Verdict panel**: "Take Route A", animated figures and a status stamp (Cleared / Caution / Severe / No travel).
- **Trip Strip**: risk ribbons for all three routes on one mile scale. Hover a ribbon and a truck drives that route on the map, with ETA and weather at that mile.
- **Corridor forecast**: a 48-hour risk timeline above the slider, so you can see when the corridor turns dangerous.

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
    API->>Router: truck alternatives (+ via-point routes if < 3)
    Router-->>API: geometry + cumulative distance/time
    API->>API: checkpoints every k miles, ETA = departure + time at mile
    API->>Meteo: ONE batched request for all checkpoints
    Meteo-->>API: hourly series
    API->>API: weather at ETA hour → risk level → summary → rank
    API-->>UI: routes, checkpoints, recommendation
    UI->>API: heatmap(corridor points)
    API-->>UI: points × 49 hours risk matrix
    Note over UI: slider only picks a column — no network while dragging
```

### Risk and recommendation

```mermaid
flowchart TD
    A[Checkpoint weather at ETA] --> B[Classify wind / rain / snow<br/>Low · Moderate · High · Severe · No Travel]
    B --> C[Take the worst]
    C --> D{Load rules}
    D -->|wind ≥ 55| NT[No Travel]
    D -->|wind 45–54 and load > 30,000 lb| NT
    D -->|wind 35–44 and load > 40,000 lb| SV[at least Severe]
    D -->|otherwise| E[keep level]
```

Routes are ranked lexicographically: **No Travel miles** (hard blocker) → **fewest Severe miles** → **fewest High miles** → **lowest mile-weighted average risk** → **shortest time**. The winning card explains *why* it won.

Threshold edges: lower bound inclusive; the *No Travel* column keeps the PDF's own operators (`≥55 mph`, `>1.00 in/hr`, `>3.0 in/hr`). Full list of decisions in [docs/requirement.md](docs/requirement.md#8-ambiguities-and-the-decisions-taken).

## Repository layout

```
backend/                  Django + DRF (stateless, no database)
  config/                 settings, urls, wsgi
  trips/
    domain/               pure logic: risk · geometry · sampling · recommend · heatmap
    providers/            I/O: routing (Valhalla/OSRM) · weather (Open-Meteo) · geocoding (Nominatim)
    api/                  serializers · views · error handler
    analysis.py           orchestrator
    tests/                37 tests (threshold edges, ETA, ranking, API)
frontend/                 React 18 + TypeScript + Vite + Leaflet
  src/components/         TripForm · MapView · HeatLayer · RouteCard · CheckpointTable · ForecastSlider
docs/                     requirement.md · research.md · plan.md · assignment.pdf
```

## Run locally

```bash
# backend  (http://localhost:8000)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DJANGO_DEBUG=1 python manage.py runserver
DJANGO_DEBUG=1 python manage.py test          # 37 tests

# frontend (http://localhost:5173, proxies /api to :8000)
cd frontend && npm install && npm run dev
npm test && npm run build
```

No API keys are needed: OSRM, Open-Meteo and Nominatim are free public services.

## API

| Endpoint | Purpose |
|----------|---------|
| `POST /api/analyze` | `{origin, destination, departure, load_lbs, interval_miles}` → routes, checkpoints, summaries, recommendation, corridor points |
| `POST /api/heatmap` | `{points, start, load_lbs}` → risk level (0–4) per point for 49 hours |
| `GET /api/geocode?q=` | Place autocomplete |
| `GET /api/health` | Health check |

`origin`/`destination` accept `"Chicago, IL"` or `{lat, lon, label}`. Errors are `{ "error": "…" }` with 400 (validation), 422 (no route / forecast out of range / unknown place) or 502 (upstream failure).

## Design notes

- **Truck-aware routing.** Routes use Valhalla's `truck` costing (13′6″ × 8′6″ × 72′, gross weight = load + 33,000 lb tare) so low bridges and truck restrictions are respected. The public Valhalla server caps trips at 1,500 km; longer trips fall back to OSRM (car) and the UI shows a warning chip.
- **Always 3 routes.** Routers often returns only 1–2 alternatives (measured), so extra routes are generated through via-points offset from the midpoint and de-duplicated by geometry. If fewer than 3 distinct routes exist, the UI shows a warning instead of inventing data.
- **True ETAs.** Checkpoint times come from OSRM's per-segment durations, not an average speed.
- **One weather round-trip.** All checkpoints (and the heatmap grid) are batched into a few Open-Meteo requests, de-duplicated on a 0.1° grid and cached for 15 min.
- **Smooth heatmap.** A custom canvas layer interpolates risk between sample points; dragging the slider repaints from an in-memory matrix.
- **Pure domain core.** All decisions live in `trips/domain` with no I/O, so they are unit-tested without mocks.

## Known limits

- Trips over ~930 mi use OSRM's *car* profile (public Valhalla distance cap); self-host Valhalla (`VALHALLA_URL`) to remove the limit.
- Forecasts reach ~15 days; departure time is interpreted in the browser's time zone.
- Free public APIs are best-effort and rate-limited.

## Deploy

Both halves are deployed on Vercel: the frontend from `frontend/` and the Django API from `backend/` (`backend/api/[...all].py` exposes the WSGI app as a Python function). Set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS=.vercel.app` and `CORS_ALLOWED_ORIGIN_REGEXES` on the API project and `VITE_API_URL` on the frontend project. Alternatives:

- **Backend → Render**: `backend/render.yaml` (set `CORS_ALLOWED_ORIGINS` to the frontend URL).
- **Frontend → Vercel**: root directory `frontend`, env `VITE_API_URL=https://<api-host>/api`.
