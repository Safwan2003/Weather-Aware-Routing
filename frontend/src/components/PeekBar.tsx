import type { Route } from "../api/types";
import { formatDuration } from "../lib/format";
import { statusFor } from "../lib/route";
import { ROUTE_COLORS, ROUTE_LETTERS } from "./MapView";
import { Stamp } from "./Stamp";

/** Compact recommended-route summary shown in the collapsed mobile sheet. */
export function PeekBar({ route }: { route: Route }) {
  const i = (parseInt(route.id.split("-")[1], 10) - 1) % 3;
  return (
    <div className="peek">
      <span className="letter big" style={{ background: ROUTE_COLORS[i] }}>{ROUTE_LETTERS[i]}</span>
      <div className="peek-main">
        <strong>Take {route.name}</strong>
        <span>
          {Math.round(route.distance_miles)} mi · {formatDuration(route.duration_s)}
        </span>
      </div>
      <Stamp status={statusFor(route.summary.worst_level)} />
    </div>
  );
}
