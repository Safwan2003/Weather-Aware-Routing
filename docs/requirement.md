# Requirements — Weather-Aware Truck Routing

Source: `docs/assignment.pdf` (Spotter, *Full Stack Developer* assessment, 2 pages). Everything below is extracted from that document; nothing is added except items marked **[Assumption]**.

## 1. Goal

Build a **React + Django** web app that helps a truck driver choose the **safest route** based on **weather, load weight, and travel time**.

## 2. User inputs

| # | Input | Notes |
|---|-------|-------|
| 1 | Origin | Free text → geocoded |
| 2 | Destination | Free text → geocoded |
| 3 | Departure date/time | Drives ETA at every checkpoint |
| 4 | Load weight | Pounds (thresholds in the rules are in lb) |

## 3. Functional requirements

| ID | Requirement |
|----|-------------|
| F1 | Generate **3 route options** using a routing API |
| F2 | Sample weather every **10 / 25 / 50 miles** (user-selectable interval) along each route |
| F3 | Use the truck's **estimated arrival time (ETA) at each checkpoint** to pick the weather forecast hour |
| F4 | Calculate weather risk using the provided risk and load rules (§4) |
| F5 | Recommend the best route, **balancing weather risk and travel time** (§5) |
| F6 | Show on a map: all routes, checkpoints, risk levels, ETAs, route summaries |
| F7 | Show a **weather heatmap along the trip corridor** with a **0–48 hour forecast slider** |

Third-party APIs for routing, geocoding and weather are allowed. **No routing engine needs to be built.**

## 4. Risk rules

Classify weather at **each checkpoint** with these thresholds:

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 mph |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

**Load rules** (override/escalate the table above):

- Wind ≥55 mph → **No Travel** for any load
- Wind 45–54 mph **and** load >30,000 lb → **No Travel**
- Wind 35–44 mph **and** load >40,000 lb → **Severe**

## 5. Route recommendation

Prefer, in this order:

1. Fewest **Severe** miles
2. Fewest **High** miles
3. Lowest **average risk**
4. Shortest **travel time**

## 6. Deliverables

- GitHub repository
- Hosted application
- 5–10 min Loom walkthrough

## 7. Evaluation weights

| Weight | Area |
|--------|------|
| 40% | Routes, weather, risk & recommendation logic |
| 40% | UI, map & heatmap smoothness and performance |
| 15% | Code quality |
| 5% | Documentation & walkthrough |

> **Prioritize correctness and clarity over extra features.**

## 8. Ambiguities and the decisions taken

| Ambiguity in the PDF | Decision **[Assumption]** |
|----------------------|---------------------------|
| Range edges overlap (rain "0.10–0.25" vs "0.25–0.50") | Lower bound inclusive, upper exclusive; "No Travel" uses the PDF's own `>` / `≥` |
| Rain/snow values "per hour" | Use hourly forecast values (in/hr) from the weather provider |
| Does "No Travel" count as Severe in the ranking? | No Travel is a hard blocker: ranked **before** Severe miles; any route with No Travel is never recommended if a clear alternative exists |
| "Miles" at a checkpoint | A checkpoint represents the stretch from itself to the next checkpoint (last one: the remainder) |
| "Average risk" | Mean of numeric levels (Low 0, Moderate 1, High 2, Severe 3, No Travel 4) weighted by miles |
| Overall level when several conditions apply | Worst of wind / rain / snow, then load rules applied |
| Units for load weight | Pounds |
| "3 route options" when the API returns fewer | Synthesise extra options via offset via-points; de-duplicate near-identical geometries |
| Forecast limit | Free forecast reaches ~16 days; departures beyond that are rejected with a clear message |
| Heatmap slider range | Hours 0–48 from the **departure time** (not from "now") |
