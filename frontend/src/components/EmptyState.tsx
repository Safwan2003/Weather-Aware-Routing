import { Icon } from "./Icon";

const STEPS: ["pin" | "route" | "shield", string][] = [
  ["pin", "Enter origin, destination, departure and load"],
  ["route", "We build 3 truck-legal routes and sample weather at your ETA"],
  ["shield", "Get the safest route plus a 48 h weather heatmap"],
];

export function EmptyState() {
  return (
    <div className="card empty">
      {STEPS.map(([ic, t], i) => (
        <div className="step" key={t} style={{ "--i": i } as React.CSSProperties}>
          <span><Icon name={ic} size={22} /></span>
          <p>{t}</p>
        </div>
      ))}
    </div>
  );
}

export function Skeleton() {
  return (
    <>
      {[0, 1, 2].map((i) => (
        <div className="card skel" key={i} style={{ "--i": i } as React.CSSProperties}>
          <i style={{ width: "40%" }} />
          <i style={{ width: "85%" }} />
          <i style={{ width: "100%", height: 9 }} />
        </div>
      ))}
    </>
  );
}
