import { useEffect, useRef, useState } from "react";
import { formatTime } from "../lib/format";

interface Props {
  start: string;
  hours: number;
  value: number;
  onChange: (h: number) => void;
  loading: boolean;
}

/** 0–48 h slider. Local state keeps the thumb responsive; parent updates are rAF-throttled. */
export function ForecastSlider({ start, hours, value, onChange, loading }: Props) {
  const [local, setLocal] = useState(value);
  const raf = useRef(0);
  useEffect(() => setLocal(value), [value]);

  const move = (h: number) => {
    setLocal(h);
    cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => onChange(h));
  };
  const at = new Date(new Date(start).getTime() + local * 3_600_000).toISOString();

  return (
    <div className="slider">
      <div className="slider-head">
        <strong>Forecast hour +{local}</strong>
        <span>{loading ? "Loading forecast…" : formatTime(at)}</span>
      </div>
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
