import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { analyze, fetchHeatmap } from "./api/client";
import type { AnalyzeRequest } from "./api/types";
import { CheckpointTable } from "./components/CheckpointTable";
import { ForecastSlider } from "./components/ForecastSlider";
import { Legend } from "./components/Legend";
import { MapView } from "./components/MapView";
import { RouteCard } from "./components/RouteCard";
import { TripForm } from "./components/TripForm";
import { EmptyState, Skeleton } from "./components/EmptyState";
import { TruckChip } from "./components/TruckChip";

export default function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);

  const heat = useMutation({ mutationFn: fetchHeatmap });
  const trip = useMutation({
    mutationFn: (req: AnalyzeRequest) => analyze(req),
    onMutate: () => {
      heat.reset();
      setHour(0);
    },
    onSuccess: (res) => {
      setSelectedId(res.recommended_route_id);
      heat.mutate({ points: res.corridor_points, start: res.departure, load_lbs: res.load_lbs });
    },
  });

  const result = trip.data ?? null;
  const selected = result?.routes.find((r) => r.id === selectedId) ?? null;
  const routes = result ? [...result.routes].sort((a, b) => a.rank - b.rank) : [];

  return (
    <div className="app">
      <aside className="side">
        <header className="hero">
          <h1>Weather-Aware Truck Routing</h1>
          <p className="muted">Pick the safest route by weather, load and travel time.</p>
        </header>
        <TripForm onSubmit={(r) => trip.mutate(r)} busy={trip.isPending} />
        {trip.isError && <div className="alert" role="alert">{trip.error.message}</div>}
        {result?.warnings.map((w) => (
          <div className="alert warn" key={w}>{w}</div>
        ))}
        {!result && !trip.isPending && !trip.isError && <EmptyState />}
        {trip.isPending && <Skeleton />}
        {result && !trip.isPending && <TruckChip result={result} />}
        {result && !trip.isPending &&
          routes.map((r) => (
            <RouteCard key={r.id} route={r} index={result.routes.indexOf(r)} selected={r.id === selectedId} onSelect={() => setSelectedId(r.id)} />
          ))}
        {selected && !trip.isPending && <CheckpointTable route={selected} />}
      </aside>

      <main className="stage">
        <MapView result={result} selectedId={selectedId} onSelect={setSelectedId} heatmap={heat.data ?? null} hour={hour} showHeat={showHeat} />
        <Legend />
        {result && (
          <div className="overlay">
            <label className="toggle">
              <input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Weather heatmap
            </label>
            {showHeat &&
              (heat.isError ? (
                <div className="alert">Heatmap unavailable: {heat.error.message}</div>
              ) : (
                <ForecastSlider start={result.departure} hours={heat.data?.hours ?? 49} value={hour} onChange={setHour} loading={heat.isPending || !heat.data} data={heat.data ?? null} />
              ))}
          </div>
        )}
        {trip.isPending && <div className="busy"><span className="spinner" />Fetching routes and forecasts…</div>}
      </main>
    </div>
  );
}
