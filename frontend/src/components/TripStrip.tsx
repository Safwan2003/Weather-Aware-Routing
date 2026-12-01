import { useRef } from "react";
import type { AnalyzeResponse, Route } from "../api/types";
import { formatDuration, formatTime } from "../lib/format";
import { LEVEL_COLORS } from "../lib/risk";
import { checkpointAt } from "../lib/route";
import { ROUTE_COLORS, ROUTE_LETTERS } from "./MapView";

export interface Hover {
  routeId: string;
  mile: number;
}

interface Props {
  result: AnalyzeResponse;
  selectedId: string | null;
  onSelect: (id: string) => void;
  hover: Hover | null;
  onHover: (h: Hover | null) => void;
}

/** Risk ribbons for every route on one shared mile scale; hovering scrubs the truck on the map. */
export function TripStrip({ result, selectedId, onSelect, hover, onHover }: Props) {
  const maxMi = Math.max(...result.routes.map((r) => r.distance_miles));
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="strip">
      <div className="dock-head">
        <h3>Trip strip</h3>
        <span className="hint">Hover a ribbon to drive the truck along that route</span>
      </div>
      {result.routes.map((r, i) => (
        <Ribbon key={r.id} route={r} index={i} maxMi={maxMi} selected={r.id === selectedId} onSelect={onSelect} hover={hover?.routeId === r.id ? hover : null} onHover={onHover} />
      ))}
      <div className="axis" aria-hidden="true">
        {ticks.map((t) => (
          <span key={t} style={{ left: `${t * 100}%` }}>
            {Math.round(t * maxMi)}
          </span>
        ))}
        <em>miles</em>
      </div>
    </div>
  );
}

function Ribbon({ route, index, maxMi, selected, onSelect, hover, onHover }: { route: Route; index: number; maxMi: number; selected: boolean; onSelect: (id: string) => void; hover: Hover | null; onHover: (h: Hover | null) => void }) {
  const track = useRef<HTMLDivElement>(null);

  const move = (clientX: number) => {
    const rect = track.current!.getBoundingClientRect();
    const mile = Math.min(route.distance_miles, Math.max(0, ((clientX - rect.left) / rect.width) * maxMi));
    onHover({ routeId: route.id, mile });
  };
  const cp = hover ? checkpointAt(route, hover.mile) : null;

  return (
    <div className={`ribbon-row ${selected ? "sel" : ""}`}>
      <button className="rb-label" onClick={() => onSelect(route.id)} aria-pressed={selected} aria-label={`Select ${route.name}`}>
        <span className="letter" style={{ background: ROUTE_COLORS[index % 3] }}>{ROUTE_LETTERS[index % 3]}</span>
        <span className="rb-meta">
          <b>{Math.round(route.distance_miles)} mi</b>
          <small>{formatDuration(route.duration_s)}</small>
        </span>
      </button>
      <div
        className="rb-track"
        ref={track}
        onPointerMove={(e) => move(e.clientX)}
        onPointerDown={(e) => move(e.clientX)}
        onPointerLeave={() => onHover(null)}
        onClick={() => onSelect(route.id)}
        onKeyDown={(e) => {
          const step = maxMi / 40;
          const cur = hover?.mile ?? 0;
          const next = e.key === "ArrowRight" ? cur + step : e.key === "ArrowLeft" ? cur - step : e.key === "Home" ? 0 : e.key === "End" ? route.distance_miles : null;
          if (next === null) return;
          e.preventDefault();
          onHover({ routeId: route.id, mile: Math.min(route.distance_miles, Math.max(0, next)) });
        }}
        onFocus={() => !hover && onHover({ routeId: route.id, mile: 0 })}
        onBlur={() => onHover(null)}
        tabIndex={0}
        role="slider"
        aria-label={`${route.name} risk by mile`}
        aria-valuemin={0}
        aria-valuemax={Math.round(route.distance_miles)}
        aria-valuenow={Math.round(hover?.mile ?? 0)}
        aria-valuetext={cp ? `Mile ${Math.round(cp.mile)}, ${cp.level_name} risk` : undefined}
      >
        <div className="rb-fill" style={{ width: `${(route.distance_miles / maxMi) * 100}%` }}>
          {route.checkpoints.filter((c) => c.segment_miles > 0).map((c) => (
            <i key={c.index} style={{ flex: c.segment_miles, background: LEVEL_COLORS[c.level] }} />
          ))}
        </div>
        {hover && cp && (
          <>
            <div className="rb-cursor" style={{ left: `${(hover.mile / maxMi) * 100}%` }} />
            <div className="rb-tip" style={{ left: `clamp(110px, ${(hover.mile / maxMi) * 100}%, calc(100% - 110px))` }}>
              <b>
                Mile {Math.round(hover.mile)} · {formatTime(cp.eta)}
              </b>
              <span>
                Wind {cp.wind_mph} · Rain {cp.rain_in_hr} · Snow {cp.snow_in_hr}
              </span>
              <span className="tip-level" style={{ color: LEVEL_COLORS[cp.level] }}>
                {cp.level_name}
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
