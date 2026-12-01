import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { AnalyzeResponse, Checkpoint, HeatmapResponse } from "../api/types";
import { formatTime } from "../lib/format";
import { LEVEL_COLORS } from "../lib/risk";
import { HeatLayer } from "./HeatLayer";

export const ROUTE_COLORS = ["#2563eb", "#be185d", "#0f9fb0"]; // validated: CVD ΔE ≥ 13
export const ROUTE_LETTERS = ["A", "B", "C"];

function FitBounds({ result }: { result: AnalyzeResponse | null }) {
  const map = useMap();
  useEffect(() => {
    if (!result) return;
    const pts = result.routes.flatMap((r) => r.geometry);
    if (pts.length) map.fitBounds(L.latLngBounds(pts), { padding: [40, 40] });
  }, [map, result]);
  return null;
}

function CheckpointPopup({ cp, route }: { cp: Checkpoint; route: string }) {
  return (
    <div className="popup">
      <strong>
        {route} · mile {cp.mile}
      </strong>
      <div>ETA {formatTime(cp.eta)}</div>
      <div>
        Wind {cp.wind_mph} mph · Rain {cp.rain_in_hr} in/hr · Snow {cp.snow_in_hr} in/hr
      </div>
      <div style={{ color: LEVEL_COLORS[cp.level], fontWeight: 700 }}>{cp.level_name}</div>
      {cp.drivers.length > 0 && <div className="muted">{cp.drivers.join("; ")}</div>}
    </div>
  );
}

interface Props {
  result: AnalyzeResponse | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
  heatmap: HeatmapResponse | null;
  hour: number;
  showHeat: boolean;
}

export function MapView({ result, selectedId, onSelect, heatmap, hour, showHeat }: Props) {
  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} className="map" preferCanvas>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds result={result} />
      {showHeat && <HeatLayer data={heatmap} hour={hour} />}

      {result?.routes.map((route, i) => {
        const selected = route.id === selectedId;
        const color = ROUTE_COLORS[i % ROUTE_COLORS.length];
        return (
          <Polyline
            key={route.id}
            positions={route.geometry}
            pathOptions={{ color, weight: selected ? 6 : 4, opacity: selected ? 0.95 : 0.55, dashArray: selected ? undefined : "8 8" }}
            eventHandlers={{ click: () => onSelect(route.id) }}
          >
            <Tooltip sticky>
              {route.name}
              {route.recommended ? " (recommended)" : ""}
            </Tooltip>
          </Polyline>
        );
      })}

      {result?.routes.map((route, i) => {
        const mid = route.geometry[Math.floor(route.geometry.length * (0.35 + i * 0.15))];
        return (
          <Marker
            key={`tag-${route.id}`}
            position={mid}
            zIndexOffset={1000}
            eventHandlers={{ click: () => onSelect(route.id) }}
            icon={L.divIcon({
              className: "",
              iconSize: [26, 26],
              html: `<div class="route-tag ${route.id === selectedId ? "on" : ""}" style="--c:${ROUTE_COLORS[i % 3]}">${ROUTE_LETTERS[i]}</div>`,
            })}
          />
        );
      })}

      {result?.routes.map((route) =>
        route.checkpoints.map((cp) => {
          const selected = route.id === selectedId;
          return (
            <CircleMarker
              key={`${route.id}-${cp.index}`}
              center={[cp.lat, cp.lon]}
              radius={selected ? 6 : 4}
              pathOptions={{
                color: "#fff",
                weight: selected ? 2 : 1,
                fillColor: LEVEL_COLORS[cp.level],
                fillOpacity: selected ? 1 : 0.6,
              }}
              eventHandlers={{ click: () => onSelect(route.id) }}
            >
              <Popup>
                <CheckpointPopup cp={cp} route={route.name} />
              </Popup>
            </CircleMarker>
          );
        }),
      )}

      {result &&
        ([
          [result.origin, "Origin", "#111"],
          [result.destination, "Destination", "#111"],
        ] as const).map(([p, label, c]) => (
          <CircleMarker key={label} center={[p.lat, p.lon]} radius={9} pathOptions={{ color: "#fff", weight: 3, fillColor: c, fillOpacity: 1 }}>
            <Tooltip permanent direction="top" offset={[0, -8]}>
              {label}
            </Tooltip>
          </CircleMarker>
        ))}
    </MapContainer>
  );
}
