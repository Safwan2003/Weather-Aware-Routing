import type { Route } from "../api/types";
import { useCountUp } from "../hooks/useCountUp";
import { formatTimeTz } from "../lib/format";
import { peaks, statusFor } from "../lib/route";
import { ROUTE_COLORS } from "./MapView";
import { Stamp } from "./Stamp";

export function Verdict({ route, departure }: { route: Route; departure: string }) {
  const miles = useCountUp(route.distance_miles);
  const minutes = useCountUp(Math.round(route.duration_s / 60));
  const m = Math.round(minutes);
  const p = peaks(route);
  const status = statusFor(route.summary.worst_level);
  const stop = route.summary.worst_level >= 4;

  return (
    <section className="verdict" key={route.id} style={{ "--route": ROUTE_COLORS[(parseInt(route.id.split("-")[1], 10) - 1) % 3] } as React.CSSProperties}>
      <div className="v-top">
        <span className="eyebrow">{stop ? "Every route is blocked" : "Recommended"}</span>
        <Stamp status={status} />
      </div>
      <h2>
        {stop ? "Move your departure" : "Take"} {!stop && <b>{route.name}</b>}
      </h2>
      <p className="why">{stop ? "A No Travel condition sits on the best route at this time. Try another departure." : route.reasons[0]}</p>

      <dl className="v-stats">
        <div>
          <dt>Distance</dt>
          <dd>
            {Math.round(miles).toLocaleString()}
            <small> mi</small>
          </dd>
        </div>
        <div>
          <dt>Drive time</dt>
          <dd>
            {Math.floor(m / 60)}
            <small> h </small>
            {(m % 60).toString().padStart(2, "0")}
            <small> m</small>
          </dd>
        </div>
        <div>
          <dt>Avg risk</dt>
          <dd>{route.summary.avg_risk.toFixed(2)}</dd>
        </div>
      </dl>

      <div className="v-line" aria-label="Departure to arrival">
        <span>
          <small>Depart</small>
          {formatTimeTz(departure)}
        </span>
        <i />
        <span>
          <small>Arrive</small>
          {formatTimeTz(route.arrival)}
        </span>
      </div>
      <p className="peaks">
        Peak on route: wind {p.wind} mph · rain {p.rain.toFixed(2)} in/hr · snow {p.snow.toFixed(1)} in/hr
      </p>
    </section>
  );
}
