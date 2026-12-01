import type { Status } from "../lib/route";

/** Rubber-stamp status mark; the animation lands it with a small thunk. */
export function Stamp({ status }: { status: Status }) {
  return (
    <div className={`stamp ${status.tone}`} role="status" aria-label={`Route status: ${status.word}`}>
      {status.word}
    </div>
  );
}
