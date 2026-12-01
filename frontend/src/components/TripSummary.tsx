import type { AnalyzeResponse } from "../api/types";
import { formatTime } from "../lib/format";

const short = (label: string) => label.split(",")[0];

export function TripSummary({ result, onEdit }: { result: AnalyzeResponse; onEdit: () => void }) {
  return (
    <button className="summary" onClick={onEdit} aria-label="Edit trip">
      <span className="s-route">
        {short(result.origin.label)} <i>→</i> {short(result.destination.label)}
      </span>
      <span className="s-meta">
        {formatTime(result.departure)} · {result.load_lbs.toLocaleString()} lb · every {result.interval_miles} mi
      </span>
      <span className="s-edit">Edit</span>
    </button>
  );
}
