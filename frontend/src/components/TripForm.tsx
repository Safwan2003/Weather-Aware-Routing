import { useState } from "react";
import type { AnalyzeRequest } from "../api/types";
import { defaultDeparture, departureBounds, localInputToIso } from "../lib/format";
import { PlaceInput, type PlaceValue } from "./PlaceInput";

const INTERVALS = [10, 25, 50] as const;

export function TripForm({ onSubmit, busy }: { onSubmit: (r: AnalyzeRequest) => void; busy: boolean }) {
  const [origin, setOrigin] = useState<PlaceValue>({ text: "Chicago, IL", place: null });
  const [dest, setDest] = useState<PlaceValue>({ text: "St. Louis, MO", place: null });
  const [departure, setDeparture] = useState(defaultDeparture());
  const [load, setLoad] = useState("42000");
  const [interval, setInterval] = useState<(typeof INTERVALS)[number]>(25);

  const bounds = departureBounds();
  const inWindow = departure >= bounds.min && departure <= bounds.max;
  const valid = origin.text.trim() && dest.text.trim() && departure && inWindow && Number(load) >= 0 && load !== "";

  return (
    <form
      className="form waybill"
      onSubmit={(e) => {
        e.preventDefault();
        if (!valid) return;
        onSubmit({
          origin: origin.place ?? origin.text.trim(),
          destination: dest.place ?? dest.text.trim(),
          departure: localInputToIso(departure),
          load_lbs: Number(load),
          interval_miles: interval,
        });
      }}
    >
      <div className="wb-head"><span>Waybill</span><span>Weather check</span></div>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} placeholder="City or address" />
      <PlaceInput label="Destination" value={dest} onChange={setDest} placeholder="City or address" />
      <div className="row">
        <div className="field">
          <label htmlFor="dep">Departure</label>
          <input id="dep" type="datetime-local" min={departureBounds().min} max={departureBounds().max} value={departure} onChange={(e) => setDeparture(e.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input id="load" type="number" min={0} max={200000} step={500} value={load} onChange={(e) => setLoad(e.target.value)} required />
        </div>
      </div>
      <div className="field">
        <span className="label">Weather checkpoint every</span>
        <div className="segmented" role="radiogroup" aria-label="Checkpoint interval">
          {INTERVALS.map((n) => (
            <button type="button" key={n} role="radio" aria-checked={interval === n} className={interval === n ? "on" : ""} onClick={() => setInterval(n)}>
              {n} mi
            </button>
          ))}
        </div>
      </div>
      {departure && !inWindow && <p className="field-error" role="alert">Pick a departure from now up to 14 days ahead; forecasts do not reach further.</p>}
      <button className="primary" type="submit" disabled={!valid || busy}>
        {busy ? "Analyzing routes…" : "Find safest route"}
      </button>
    </form>
  );
}

