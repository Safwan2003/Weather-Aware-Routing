import { useCallback, useEffect, useMemo, useRef, useState } from "react";

export type Snap = "peek" | "half" | "full";
const ORDER: Snap[] = ["peek", "half", "full"];
const PEEK_PX = 150;

export function useMobile(): boolean {
  const q = "(max-width: 860px)";
  const [m, setM] = useState(() => window.matchMedia(q).matches);
  useEffect(() => {
    const mq = window.matchMedia(q);
    const on = () => setM(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return m;
}

/**
 * Draggable bottom sheet with three snap points; drag from the handle, tap it to cycle.
 * While dragging the element is moved directly (no React renders) so the map layers stay idle.
 */
export function useSheet(snap: Snap, setSnap: (s: Snap) => void) {
  const [vh, setVh] = useState(window.innerHeight);
  const ref = useRef<HTMLElement>(null);
  const dragRef = useRef<{ startY: number; start: number; moved: boolean; v: number; lastY: number; lastT: number; y: number } | null>(null);

  useEffect(() => {
    const on = () => setVh(window.innerHeight);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);

  const height = Math.round(vh * 0.92);
  const visible = useMemo(() => ({ peek: PEEK_PX, half: Math.round(vh * 0.55), full: height }), [vh, height]);
  const offsetFor = useCallback((s: Snap) => vh - visible[s], [vh, visible]);

  const onPointerDown = (e: React.PointerEvent) => {
    dragRef.current = { startY: e.clientY, start: offsetFor(snap), moved: false, v: 0, lastY: e.clientY, lastT: performance.now(), y: offsetFor(snap) };
    try {
      e.currentTarget.setPointerCapture(e.pointerId);
    } catch {
      /* synthetic or already-released pointer */
    }
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const d = dragRef.current;
    if (!d) return;
    const dy = e.clientY - d.startY;
    if (Math.abs(dy) > 5) d.moved = true;
    const now = performance.now();
    d.v = (e.clientY - d.lastY) / Math.max(1, now - d.lastT);
    d.lastY = e.clientY;
    d.lastT = now;
    d.y = Math.min(offsetFor("peek"), Math.max(offsetFor("full"), d.start + dy));
    if (d.moved && ref.current) {
      ref.current.style.transition = "none";
      ref.current.style.transform = `translateY(${d.y}px)`;
    }
  };
  const onPointerUp = () => {
    const d = dragRef.current;
    dragRef.current = null;
    if (!d) return;
    const next: Snap = !d.moved
      ? ORDER[(ORDER.indexOf(snap) + 1) % 3]
      : ORDER.reduce((best, s) => (Math.abs(offsetFor(s) - (d.y + d.v * 160)) < Math.abs(offsetFor(best) - (d.y + d.v * 160)) ? s : best));
    if (ref.current) {
      ref.current.style.transition = "transform .45s cubic-bezier(.22,1,.36,1)";
      ref.current.style.transform = `translateY(${offsetFor(next)}px)`;
    }
    setSnap(next);
  };

  return {
    ref,
    handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel: onPointerUp },
    style: {
      height,
      transform: `translateY(${offsetFor(snap)}px)`,
      transition: "transform .45s cubic-bezier(.22,1,.36,1)",
      paddingBottom: height - visible[snap] + 28,
      overflowY: snap === "peek" ? "hidden" : "auto",
    } as React.CSSProperties,
  };
}
