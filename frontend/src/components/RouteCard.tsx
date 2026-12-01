import type { LevelIndex, Route } from "../api/types";
import { formatDuration, formatMiles, formatTime } from "../lib/format";
import { LEVELS, LEVEL_COLORS } from "../lib/risk";
import { ROUTE_COLORS, ROUTE_LETTERS } from "./MapView";

interface Props {
  route: Route;
  index: number;
  selected: boolean;
  onSelect: () => void;
}

export function RouteCard({ route, index, selected, onSelect }: Props) {
  const m = route.summary.miles_by_level;
  const total = Math.max(1, route.distance_miles);
  return (
    <button className={`card route ${selected ? "selected" : ""}`} style={{ "--i": index } as React.CSSProperties} onClick={onSelect} aria-pressed={selected}>
      <div className="route-head">
        <span className="letter" style={{ background: ROUTE_COLORS[index % ROUTE_COLORS.length] }}>{ROUTE_LETTERS[index % 3]}</span>
        <strong>{route.name}</strong>
        {route.recommended && <span className="badge good">Recommended</span>}
        <span className="rank">#{route.rank}</span>
      </div>
      <div className="stats">
        <span>{formatMiles(route.distance_miles)}</span>
        <span>{formatDuration(route.duration_s)}</span>
        <span>Arrive {formatTime(route.arrival)}</span>
      </div>
      <div className="bar" role="img" aria-label="Miles by risk level">
        {LEVELS.map((name, i) =>
          m[name] > 0 ? <i key={name} style={{ width: `${(m[name] / total) * 100}%`, background: LEVEL_COLORS[i as LevelIndex] }} title={`${name}: ${Math.round(m[name])} mi`} /> : null,
        )}
      </div>
      <div className="risk-line">
        <span>Severe {Math.round(m["Severe"])} mi</span>
        <span>High {Math.round(m["High"])} mi</span>
        <span>Avg risk {route.summary.avg_risk.toFixed(2)}</span>
        {m["No Travel"] > 0 && <span className="danger">No Travel {Math.round(m["No Travel"])} mi</span>}
      </div>
      {route.reasons.map((r) => (
        <p className="reason" key={r}>
          {r}
        </p>
      ))}
    </button>
  );
}
