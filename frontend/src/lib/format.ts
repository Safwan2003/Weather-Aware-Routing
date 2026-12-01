export function formatDuration(seconds: number): string {
  const totalMin = Math.round(seconds / 60);
  const h = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  return h > 0 ? `${h} h ${m.toString().padStart(2, "0")} min` : `${m} min`;
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export const formatMiles = (m: number) => `${Math.round(m).toLocaleString()} mi`;

/** `<input type="datetime-local">` value -> ISO string carrying the browser's UTC offset. */
export function localInputToIso(value: string): string {
  return new Date(value).toISOString();
}

/** Default departure: next full hour, as a datetime-local value in local time. */
export function defaultDeparture(now = new Date()): string {
  const d = new Date(now);
  d.setHours(d.getHours() + 1, 0, 0, 0);
  const pad = (n: number) => n.toString().padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

const pad = (n: number) => n.toString().padStart(2, "0");
const toInput = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

/** Allowed departure window for the form: the current hour up to 14 days ahead (forecast limit minus trip time). */
export function departureBounds(now = new Date()): { min: string; max: string } {
  const start = new Date(now);
  start.setMinutes(0, 0, 0);
  const end = new Date(now.getTime() + 14 * 86_400_000);
  return { min: toInput(start), max: toInput(end) };
}

/** Like formatTime, with the browser's time-zone abbreviation. */
export function formatTimeTz(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  });
}

/** ISO instant -> `<input type="datetime-local">` value in the browser's time zone. */
export function isoToLocalInput(iso: string): string {
  return toInput(new Date(iso));
}
