import type { Route } from "../api/types";
import { formatTime } from "../lib/format";
import { LEVEL_COLORS } from "../lib/risk";

export function CheckpointTable({ route }: { route: Route }) {
  return (
    <div className="card">
      <h3>{route.name} checkpoints</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mile</th>
              <th>ETA</th>
              <th>Wind</th>
              <th>Rain</th>
              <th>Snow</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((cp) => (
              <tr key={cp.index}>
                <td>{cp.mile}</td>
                <td>{formatTime(cp.eta)}</td>
                <td>{cp.wind_mph}</td>
                <td>{cp.rain_in_hr}</td>
                <td>{cp.snow_in_hr}</td>
                <td title={cp.drivers.join("; ")}>
                  <span className="pill" style={{ background: LEVEL_COLORS[cp.level] }}>
                    {cp.level_name}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">Wind mph · rain and snow in/hr at the truck’s ETA.</p>
    </div>
  );
}
