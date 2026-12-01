import L from "leaflet";
import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import type { HeatmapResponse } from "../api/types";
import { colorAt } from "../lib/risk";

const CELL = 8; // px per heat cell; the low-res buffer is upscaled with smoothing for a soft look
const INFLUENCE_MILES = 22;
const MIN_R = 28;
const MAX_R = 170;

/**
 * Canvas layer that interpolates risk between sample points (inverse-distance weighting).
 * Slider moves only change which hour's values are painted: no network, no re-projection.
 */
class RiskHeat extends L.Layer {
  private canvas!: HTMLCanvasElement;
  private px: { x: number; y: number }[] = [];
  private data: HeatmapResponse | null = null;
  private hour = 0;
  private frame = 0;
  private radius = 60;

  setData(data: HeatmapResponse | null) {
    this.data = data;
    this.project();
    this.schedule();
  }

  setHour(h: number) {
    this.hour = h;
    this.schedule();
  }

  onAdd(map: L.Map) {
    if (!map.getPane("heatPane")) {
      map.createPane("heatPane").style.zIndex = "350";
      map.getPane("heatPane")!.style.pointerEvents = "none";
    }
    this.canvas = L.DomUtil.create("canvas", "risk-heat") as HTMLCanvasElement;
    map.getPane("heatPane")!.appendChild(this.canvas);
    map.on("moveend zoomend resize", this.onMove, this);
    this.onMove();
    return this;
  }

  onRemove(map: L.Map) {
    map.off("moveend zoomend resize", this.onMove, this);
    cancelAnimationFrame(this.frame);
    this.canvas.remove();
    return this;
  }

  private onMove() {
    this.project();
    this.schedule();
  }

  private project() {
    const map = this._map;
    if (!map || !this.data) return;
    const size = map.getSize();
    this.canvas.width = size.x;
    this.canvas.height = size.y;
    L.DomUtil.setPosition(this.canvas, map.containerPointToLayerPoint([0, 0]));
    this.px = this.data.points.map((p) => map.latLngToContainerPoint([p.lat, p.lon]));
    const mid = map.getCenter();
    const metersPerPx = (40075016.686 * Math.cos((mid.lat * Math.PI) / 180)) / (256 * 2 ** map.getZoom());
    this.radius = Math.min(MAX_R, Math.max(MIN_R, (INFLUENCE_MILES * 1609.344) / metersPerPx));
  }

  private schedule() {
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(() => this.draw());
  }

  private draw() {
    const { canvas, data } = this;
    if (!canvas || !this._map) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!data) return;

    const cols = Math.ceil(canvas.width / CELL);
    const rows = Math.ceil(canvas.height / CELL);
    const buf = document.createElement("canvas");
    buf.width = cols;
    buf.height = rows;
    const bctx = buf.getContext("2d")!;
    const img = bctx.createImageData(cols, rows);
    const R = this.radius;
    const h = Math.min(this.hour, data.hours - 1);
    const vals = data.points.map((p) => p.levels[h]);

    for (let r = 0; r < rows; r++) {
      const cy = r * CELL + CELL / 2;
      for (let c = 0; c < cols; c++) {
        const cx = c * CELL + CELL / 2;
        let wSum = 0;
        let vSum = 0;
        for (let i = 0; i < this.px.length; i++) {
          const dx = cx - this.px[i].x;
          if (dx > R || dx < -R) continue;
          const dy = cy - this.px[i].y;
          if (dy > R || dy < -R) continue;
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d >= R) continue;
          const w = (1 - d / R) ** 2;
          wSum += w;
          vSum += w * vals[i];
        }
        if (wSum === 0) continue;
        const [rr, gg, bb] = colorAt(vSum / wSum);
        const o = (r * cols + c) * 4;
        img.data[o] = rr;
        img.data[o + 1] = gg;
        img.data[o + 2] = bb;
        // Low is drawn faintly so Moderate and above stand out; alpha rises with the level.
        const avg = vSum / wSum;
        img.data[o + 3] = Math.round(Math.min(1, wSum * 1.4) * (62 + avg * 48));
      }
    }
    bctx.putImageData(img, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(buf, 0, 0, canvas.width, canvas.height);
  }
}

export function HeatLayer({ data, hour }: { data: HeatmapResponse | null; hour: number }) {
  const map = useMap();
  const layer = useRef<RiskHeat>();

  useEffect(() => {
    const l = new RiskHeat();
    layer.current = l;
    l.addTo(map);
    return () => {
      l.remove();
    };
  }, [map]);

  useEffect(() => layer.current?.setData(data), [data]);
  useEffect(() => layer.current?.setHour(hour), [hour]);
  return null;
}
