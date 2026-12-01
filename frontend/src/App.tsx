import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useMobile, useSheet, type Snap } from "./hooks/useSheet";
import { PeekBar } from "./components/PeekBar";
import { analyze, fetchHeatmap } from "./api/client";
import type { AnalyzeRequest } from "./api/types";
import { CheckpointTable } from "./components/CheckpointTable";
import { EmptyState, Skeleton } from "./components/EmptyState";
import { ForecastSlider } from "./components/ForecastSlider";
import { Legend } from "./components/Legend";
import { MapView } from "./components/MapView";
import { RouteCard } from "./components/RouteCard";
import { ThemeToggle } from "./components/ThemeToggle";
import { TripForm } from "./components/TripForm";
import { TripStrip, type Hover } from "./components/TripStrip";
import { TripSummary } from "./components/TripSummary";
import { TruckChip } from "./components/TruckChip";
import { Verdict } from "./components/Verdict";

export default function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);
  const [hover, setHover] = useState<Hover | null>(null);
  const [formOpen, setFormOpen] = useState(true);
  const [tab, setTab] = useState<"routes" | "checkpoints">("routes");
  const [dockOpen, setDockOpen] = useState(true);
  const lastRequest = useRef<AnalyzeRequest | null>(null);
  const mobile = useMobile();
  const [snap, setSnap] = useState<Snap>("half");
  const sheet = useSheet(snap, setSnap);

  const heat = useMutation({ mutationFn: fetchHeatmap });
  const trip = useMutation({
    mutationFn: (req: AnalyzeRequest) => {
      lastRequest.current = req;
      return analyze(req);
    },
    onMutate: () => {
      heat.reset();
      setHour(0);
      setHover(null);
      setSnap("peek"); // show the map with the routes first
    },
    onError: () => setSnap("half"),
    onSuccess: (res) => {
      setSnap("peek");
      setSelectedId(res.recommended_route_id);
      setFormOpen(false);
      setTab("routes");
      heat.mutate({ points: res.corridor_points, start: res.departure, load_lbs: res.load_lbs });
    },
  });

  const result = trip.data ?? null;
  const selected = result?.routes.find((r) => r.id === selectedId) ?? null;
  const best = result?.routes.find((r) => r.recommended) ?? null;
  useEffect(() => {
    document.documentElement.classList.toggle("is-mobile", mobile);
  }, [mobile]);
  const routes = result ? [...result.routes].sort((a, b) => a.rank - b.rank) : [];

  const dockContent = result && (
    <div className="dock-body">
      <TripStrip result={result} selectedId={selectedId} onSelect={setSelectedId} hover={hover} onHover={setHover} />
      <div className="forecast">
        <div className="dock-head">
          <h3>Corridor forecast</h3>
          <label className="toggle">
            <input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Heatmap
          </label>
        </div>
        {heat.isError ? (
          <div className="alert">Heatmap unavailable: {heat.error.message}</div>
        ) : (
          <ForecastSlider start={result.departure} hours={heat.data?.hours ?? 49} value={hour} onChange={setHour} loading={heat.isPending || !heat.data} data={heat.data ?? null} />
        )}
      </div>
    </div>
  );

  return (
    <div className={`app ${result ? "has-result" : ""} snap-${snap}`}>
      <aside className="side" ref={sheet.ref} style={mobile ? sheet.style : undefined}>
        {mobile && (
          <div className="sheet-head" {...sheet.handlers}>
            <span className="grabber" />
            {best && !trip.isPending && snap === "peek" && <PeekBar route={best} />}
            {trip.isPending && <div className="peek"><span className="spinner" /> Building routes…</div>}
          </div>
        )}
        <header className="brand">
          <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
            <rect width="34" height="34" rx="9" fill="var(--chalk)" />
            <path d="M6 22h14v-9H6zM20 16h5l3 3.5V22h-8z" fill="var(--bg)" />
            <circle cx="11" cy="23" r="2.2" fill="var(--chalk)" stroke="var(--bg)" strokeWidth="1.6" />
            <circle cx="23" cy="23" r="2.2" fill="var(--chalk)" stroke="var(--bg)" strokeWidth="1.6" />
          </svg>
          <div>
            <span className="kicker">Weather-aware</span>
            <h1>Truck Routing</h1>
          </div>
          <ThemeToggle />
        </header>

        {result && !formOpen && <TripSummary result={result} onEdit={() => { setFormOpen(true); if (mobile) setSnap("full"); }} />}
        <div className="collapse" data-open={formOpen}>
          <div>
            <TripForm onSubmit={(r) => trip.mutate(r)} busy={trip.isPending} />
          </div>
        </div>

        {trip.isError && (
          <div className="alert" role="alert">
            {trip.error.message}
            <button className="retry" onClick={() => lastRequest.current && trip.mutate(lastRequest.current)}>Try again</button>
          </div>
        )}
        {result?.warnings.map((w) => (
          <div className="alert warn" key={w}>{w}</div>
        ))}
        {!result && !trip.isPending && !trip.isError && <EmptyState />}
        {trip.isPending && <Skeleton />}

        {result && !trip.isPending && best && (
          <>
            <Verdict route={best} departure={result.departure} />
            <TruckChip result={result} />
            <div className="tabs" role="tablist">
              {(["routes", "checkpoints"] as const).map((t) => (
                <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>
                  {t === "routes" ? "Routes" : "Checkpoints"}
                </button>
              ))}
            </div>
            {tab === "routes" &&
              routes.map((r) => (
                <RouteCard key={r.id} route={r} best={best} index={result.routes.indexOf(r)} selected={r.id === selectedId} onSelect={() => setSelectedId(r.id)} />
              ))}
            {tab === "checkpoints" && selected && <CheckpointTable route={selected} />}
            {mobile && <div className="mdock">{dockContent}</div>}
          </>
        )}
      </aside>

      <main className="stage">
        <MapView result={result} selectedId={selectedId} onSelect={setSelectedId} heatmap={heat.data ?? null} hour={hour} showHeat={showHeat} hover={hover} />
        <Legend />
        {!result && !trip.isPending && !mobile && <div className="map-hint">Plan a trip to see three truck routes, weather at every checkpoint and a 48-hour heatmap.</div>}
        {trip.isPending && <div className="busy"><span className="spinner" />Building routes and reading forecasts…</div>}

        {result && !mobile && (
          <section className={`dock ${dockOpen ? "" : "min"}`}>
            <button className="dock-toggle" onClick={() => setDockOpen((o) => !o)} aria-expanded={dockOpen} aria-label="Toggle dock">
              <span />
            </button>
            {dockOpen && dockContent}
          </section>
        )}
      </main>
    </div>
  );
}
