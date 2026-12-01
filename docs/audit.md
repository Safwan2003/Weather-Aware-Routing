# Audit: logic, UI/UX, functionality

Method: code review, a live probe of the deployed API, and browser tests of the deployed app on desktop and mobile widths. "Verified" means observed, not assumed.

## Status after the fix pass

Fixed, verified on the live deployment:

| # | What changed | How it was verified |
|---|--------------|---------------------|
| 1 | Weather requests retry with backoff (honouring `Retry-After`); very long trips widen the checkpoint spacing (Seattle→Miami at 10 mi: 335 → 134 checkpoints per route) | Live run: 3,363-mile trip returned in 5.2 s with no 429; unit tests for retry/give-up/network errors |
| 2 | CORS is pinned to the frontend origin; localhost is allowed only in debug; allowed hosts narrowed to the API host | Live preflight: evil origin and localhost blocked, frontend origin allowed |
| 3 | Per-client rate limits (analyze 20/min, heatmap 30/min, geocode 60/min) | Live: 70 geocode calls gave 60 × 200 and 10 × 429; unit test |
| 6 | Friendly messages instead of "HTTP 429"; a "Try again" button on the error banner | Unit tests assert no status codes leak; UI wired to the last request |
| 7 | Detours capped at 1.6× duration / 1.5× distance (LA→Phoenix worst route 754 → 574 min) | Live run; unit test |
| 9 | Overweight loads get a clear warning (gross over 80,000 lb) | Live run with 120,000 lb; unit tests |
| 13 | The verdict shows time-zone abbreviations | Seen in the live app (`GMT+5`) |
| 17 | Trip Strip ribbons are focusable sliders (arrow keys, Home/End) with ARIA values | Checked in Chrome (3 sliders, `tabindex=0`) |
| 18 | Faint "Low" heat, legend and forecast key | Seen in the live app |
| 19 | Departure input limited to now → 14 days, with an inline message | Checked in Chrome (`min`/`max` set); unit test |
| 23 | GitHub Actions workflow runs backend tests and the frontend tests and build | Added in `.github/workflows/ci.yml` |

Still open (lower risk, not in this pass):

- **#3 (partly):** limits use a per-instance cache, so they blunt bursts but are not a global cap. A hard cap needs an edge firewall or a shared cache.
- **#4, #5:** public geocoding, routing and weather services are still shared free endpoints; a persistent cache and paid or self-hosted services are the production answer.
- **#8, #10, #11, #12, #14, #15:** ranking tolerance, hours of service and weather slow-downs, between-checkpoint sampling, gusts, car fallback beyond ~930 mi, forecast-confidence note.
- **#16:** real-device test of the mobile swipe; theme toggle while the sheet is collapsed.
- **#20, #21, #22, #24:** shareable URL and export, vector basemap, hover re-render cost, error tracking. Lint and end-to-end tests are also not yet added.

## What checked out

| Area | Evidence |
|------|----------|
| Weather correctness | A checkpoint's wind at its ETA hour (7.2 mph) matched Open-Meteo queried directly for the same hour |
| Risk rules | 39 backend tests cover every threshold edge and each load rule |
| Edge cases | Short trip (Chicago→Evanston, 3 routes), departure 3 days ago, departure +14 days: all handled |
| Dependencies | `npm audit` reports 0 vulnerabilities |
| Repository hygiene | No secrets or tokens tracked; GitHub lists a single contributor; no attribution trailers |
| Latency | API health ~0.45 s; a typical analysis 1–7 s |

## Findings and recommended fixes

Severity: **High** = can break the product or exposes it; **Medium** = wrong or misleading in some cases; **Low** = polish.

### Reliability and security

| # | Sev | Finding | Fix |
|---|-----|---------|-----|
| 1 | High | **Weather rate limit.** Seattle→Miami at 10 mi (about 1,000 checkpoints) triggered Open-Meteo HTTP 429; the next requests from the shared server IP failed with 502 until it cleared. No retry, no persistent cache. | Retry with backoff and `Retry-After`; coarser sampling grid; adaptive interval for long trips; persistent cache (KV/Redis); own Open-Meteo key or self-host |
| 2 | High | **CORS allows any `*.vercel.app` origin** (verified: an arbitrary `evil-site.vercel.app` origin was echoed back). | Pin `CORS_ALLOWED_ORIGINS` to the frontend URL |
| 3 | High | **No abuse protection.** One public POST fans out to many upstream calls. | Rate limiting (edge firewall or shared-store throttles); cap checkpoints per request |
| 4 | Medium | Public Nominatim/OSRM/Valhalla/Open-Meteo are used from shared serverless IPs, against fair-use terms for production. | Paid or self-hosted instances; keep attribution |
| 5 | Medium | The in-memory cache is per serverless instance, so it rarely hits. | Shared cache (see #1) |
| 6 | Low | Raw upstream messages ("HTTP 429") reach the user. | Friendly copy plus a Retry button |

### Logic

| # | Sev | Finding | Fix |
|---|-----|---------|-----|
| 7 | Medium | **Impractical detour routes.** LA→Phoenix returned alternatives of 435 mi / 556 min and 569 mi / 754 min against a 374 mi / 383 min best (up to 2× the time). | Cap synthesised detours (about 1.3× duration), label them "detour" |
| 8 | Medium | **Pure lexicographic ranking** lets a much slower route win on a tiny risk difference (0.1 mi tolerance only). | Add tolerance bands and show the time cost of the safer pick |
| 9 | Medium | **Overweight loads accepted silently** (120,000 lb load = 153,000 lb gross against an 80,000 lb legal limit). | Validate and warn; expose truck height/axles/hazmat in the form |
| 10 | Medium | **ETAs are drive time only**: no hours-of-service rest, traffic or weather slow-downs (Seattle→Miami shows 58 h with no stops). | Add HOS breaks and weather-based speed factors |
| 11 | Medium | Weather is read at the start of each segment only; a 50 mi gap can miss a storm cell between checkpoints. | Take the worst of the hours around the segment, or add midpoints |
| 12 | Low | Sustained wind only; gusts matter for high-profile trucks. | Use `wind_gusts_10m` as an extra signal |
| 13 | Low | Times use the browser time zone with no label; departure is not in the origin's zone. | Show zone abbreviations; interpret in the origin zone |
| 14 | Low | Trips over ~930 mi fall back to car routing. | Self-host Valhalla or route in truck segments |
| 15 | Low | Forecast skill is low beyond ~7 days with no disclaimer. | Show a confidence note for far departures |

### UI/UX

| # | Sev | Finding | Fix |
|---|-----|---------|-----|
| 16 | Medium | **Mobile touch swipe is unverified on a real device.** A scripted swipe works (collapsed→full); the sheet drags only from its handle area, and the theme toggle is hidden while collapsed. | Test on real hardware; allow dragging from content at scroll-top; add a toggle to the collapsed state |
| 17 | Medium | **Keyboard and screen-reader gaps.** Trip Strip ribbons and timeline bars are pointer-only; map markers are not reachable. | Focusable ribbons with arrow-key scrubbing; an accessible summary table |
| 18 | Medium | The heatmap paints "Low" as a solid green wash, which dominates the map and hides the real signal. | Render Low faintly and emphasise Moderate and above; add a heat legend |
| 19 | Low | Date input accepts out-of-range values; the server rejects them. | `min`/`max` plus presets (Now, +2 h, tomorrow 6 am) |
| 20 | Low | No shareable URL, recent trips or export for dispatch. | Encode the trip in the URL; add PDF/CSV export |
| 21 | Low | Dark mode inverts OSM raster tiles with a CSS filter; labels look soft. | A vector basemap with a native dark style |
| 22 | Low | Every hover re-renders the whole map layer tree. | Memoise the map, move hover to a ref or context |

### Quality and process

| # | Sev | Finding | Fix |
|---|-----|---------|-----|
| 23 | Medium | No CI, linter or formatter; no component or end-to-end tests. | GitHub Actions (tests + build), ruff/eslint, a Playwright smoke test |
| 24 | Low | No error tracking or upstream health reporting. | Sentry plus an upstream check on `/api/health` |

## Suggested order

1. Pin CORS, add retry/backoff and adaptive sampling, cap detours, warn on overweight, constrain the date input, friendly errors (#1, #2, #6, #7, #9, #19).
2. Add rate limiting, a shared cache, CI, the keyboard and mobile fixes (#3, #5, #16, #17, #23).
3. Model hours of service and weather slow-downs, show time zones, make the heatmap quieter (#10, #13, #18).
