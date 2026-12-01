import { LEVELS, LEVEL_COLORS } from "../lib/risk";
import type { LevelIndex } from "../api/types";

export function Legend() {
  return (
    <div className="legend" aria-label="Risk legend">
      <b className="legend-title">Risk level</b>
      {LEVELS.map((name, i) => (
        <span key={name}>
          <i style={{ background: LEVEL_COLORS[i as LevelIndex] }} />
          {name}
        </span>
      ))}
      <small className="legend-note">Dots: ETA checkpoints · Glow: forecast hour</small>
    </div>
  );
}
