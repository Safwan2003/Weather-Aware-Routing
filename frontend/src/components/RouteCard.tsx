import type { LevelIndex, Route } from "../api/types";
import { formatDuration } from "../lib/format";
import { LEVELS, LEVEL_COLORS } from "../lib/risk";
import { ROUTE_COLORS, ROUTE_LETTERS } from "./MapView";

interface Props {
  route: Route;
  best: Route;
  index: number;
  selected: boolean;
  onSelect: () => void;
}

export function RouteCard({ route, best, index, selected, onSelect }: Props) {
  const m = route.summary.miles_by_level;
  const total = Math.max(1, route.distance_miles);
  const dMin = Math.round((route.duration_s - best.duration_s) / 60);
  const dMi = Math.round(route.distance_miles - best.distance_miles);
  const sign = (n: number) => (n > 0 ? `+${n}` : `${n}`);

  return (
    <button className={`route ${selected ? "selected" : ""}`} style={{ "--i": index } as React.CSSProperties} onClick={onSelect} aria-pressed={selected}>
      <div className="route-head">
        <span className="letter" style={{ background: ROUTE_COLORS[index % 3] }}>{ROUTE_LETTERS[index % 3]}</span>
        <strong>{route.name}</strong>
        {route.recommended ? <span className="badge">Best pick</span> : <span className="delta">{sign(dMin)} min · {sign(dMi)} mi</span>}
        <span className="rank">#{route.rank}</span>
      </div>
      <div className="stats">
        <span>{Math.round(route.distance_miles)} mi</span>
        <span>{formatDuration(route.duration_s)}</span>
        <span>Severe {Math.round(m["Severe"])} mi</span>
        <span>High {Math.round(m["High"])} mi</span>
      </div>
      <div className="bar" role="img" aria-label="Miles by risk level">
        {LEVELS.map((name, i) =>
          m[name] > 0 ? <i key={name} style={{ width: `${(m[name] / total) * 100}%`, background: LEVEL_COLORS[i as LevelIndex] }} title={`${name}: ${Math.round(m[name])} mi`} /> : null,
        )}
      </div>
      {m["No Travel"] > 0 && <p className="danger">No Travel on {Math.round(m["No Travel"])} mi</p>}
    </button>
  );
}
