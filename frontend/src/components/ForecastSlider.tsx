import { useEffect, useRef, useState } from "react";
import type { HeatmapResponse } from "../api/types";
import { formatTime } from "../lib/format";
import { LEVEL_COLORS, LEVELS } from "../lib/risk";

interface Props {
  start: string;
  hours: number;
  value: number;
  onChange: (h: number) => void;
  loading: boolean;
  data: HeatmapResponse | null;
}

/** 0–48 h slider. Local state keeps the thumb responsive; parent updates are rAF-throttled. */
export function ForecastSlider({ start, hours, value, onChange, loading, data }: Props) {
  const [local, setLocal] = useState(value);
  const raf = useRef(0);
  useEffect(() => setLocal(value), [value]);

  const move = (h: number) => {
    setLocal(h);
    cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => onChange(h));
  };
  // worst level anywhere in the corridor, per forecast hour
  const worst = data ? Array.from({ length: hours }, (_, h) => Math.max(...data.points.map((p) => p.levels[h]))) as (0 | 1 | 2 | 3 | 4)[] : [];
  const at = new Date(new Date(start).getTime() + local * 3_600_000).toISOString();

  return (
    <div className="slider">
      <div className="slider-head">
        <strong>Forecast hour +{local}</strong>
        <span>{loading ? "Loading forecast…" : formatTime(at)}</span>
      </div>
      {worst.length > 0 && (
        <div className="timeline" role="img" aria-label="Worst corridor risk for each forecast hour">
          {worst.map((lv, h) => (
            <i key={h} className={h === local ? "now" : ""} style={{ height: `${28 + lv * 18}%`, background: LEVEL_COLORS[lv] }} title={`+${h} h: ${LEVELS[lv]}`} onClick={() => move(h)} />
          ))}
        </div>
      )}
      <input
        type="range"
        min={0}
        max={hours - 1}
        step={1}
        value={local}
        disabled={loading}
        onChange={(e) => move(Number(e.target.value))}
        aria-label="Forecast hour from departure"
      />
      <div className="slider-scale">
        {[0, 12, 24, 36, 48].map((h) => (
          <span key={h}>{h}h</span>
        ))}
      </div>
    </div>
  );
}
