import L from "leaflet";
import { useEffect, useRef, useState } from "react";
import { Marker } from "react-leaflet";
import type { Route } from "../api/types";
import { positionAt } from "../lib/route";
import type { Hover } from "./TripStrip";

const icon = L.divIcon({
  className: "truck-icon",
  iconSize: [40, 40],
  iconAnchor: [20, 20],
  html: `<div class="truck-pulse"></div><svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true"><circle cx="20" cy="20" r="17" fill="#0c1418" stroke="#fff" stroke-width="2"/><path d="M10 15h12v9H10zM22 17.5h4.2l2.8 3V24H22z" fill="#fff"/><circle cx="14" cy="25.5" r="2" fill="#fff" stroke="#0c1418" stroke-width="1.2"/><circle cx="25" cy="25.5" r="2" fill="#fff" stroke="#0c1418" stroke-width="1.2"/></svg>`,
});

/** Truck that drives the route once on arrival, then follows the Trip Strip cursor. */
export function TruckLayer({ route, hover, introKey }: { route: Route | null; hover: Hover | null; introKey: unknown }) {
  const [pos, setPos] = useState<[number, number] | null>(null);
  const scrubbed = useRef(false);

  useEffect(() => {
    if (!route) return setPos(null);
    scrubbed.current = false;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return setPos(positionAt(route, 0));
    const t0 = performance.now();
    const duration = 2800;
    let raf = 0;
    const step = (t: number) => {
      if (scrubbed.current) return;
      const p = Math.min(1, (t - t0) / duration);
      setPos(positionAt(route, (1 - (1 - p) ** 3) * route.distance_miles));
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // restart only when a new analysis arrives
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [introKey]);

  useEffect(() => {
    if (hover && route && hover.routeId === route.id) {
      scrubbed.current = true;
      setPos(positionAt(route, hover.mile));
    }
  }, [hover, route]);

  return pos ? <Marker position={pos} icon={icon} interactive={false} zIndexOffset={2000} /> : null;
}
