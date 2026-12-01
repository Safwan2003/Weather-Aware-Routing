import type { AnalyzeResponse } from "../api/types";

const ft = (m: number) => `${Math.floor(m * 3.28084)}′${Math.round((m * 3.28084 % 1) * 12)}″`;

export function TruckChip({ result }: { result: AnalyzeResponse }) {
  const truck = result.routing_profile === "truck";
  return (
    <div className={`chip ${truck ? "ok" : "warn"}`}>
      <span className="chip-ic">{truck ? "🚛" : "🚗"}</span>
      <div>
        <strong>{truck ? "Truck-restricted routing" : "Standard road routing"}</strong>
        <span>
          {truck
            ? `${ft(result.truck.height_m)} tall · ${ft(result.truck.width_m)} wide · ${ft(result.truck.length_m)} long · ${result.truck.gross_lbs.toLocaleString()} lb gross`
            : "Truck profile unavailable for this trip"}
        </span>
      </div>
    </div>
  );
}
