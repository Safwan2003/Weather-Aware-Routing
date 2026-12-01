"""Route summaries and the recommendation ranking."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .models import Checkpoint, RouteSummary
from .risk import Level


def summarize(checkpoints: Sequence[Checkpoint]) -> RouteSummary:
    """Mile-weighted level totals and average risk (Low=0 … No Travel=4)."""
    by_level: dict[Level, float] = {lv: 0.0 for lv in Level}
    total = 0.0
    weighted = 0.0
    for cp in checkpoints:
        by_level[cp.level] += cp.segment_miles
        total += cp.segment_miles
        weighted += cp.segment_miles * int(cp.level)
    avg = weighted / total if total > 0 else float(int(checkpoints[-1].level)) if checkpoints else 0.0
    return RouteSummary(miles_by_level=by_level, avg_risk=avg)


@dataclass(frozen=True)
class Candidate:
    route_id: str
    summary: RouteSummary
    duration_s: float


def sort_key(c: Candidate) -> tuple:
    """Lexicographic preference (smaller is better).

    ``no_travel`` comes first: a route we are told a truck must not drive is never
    preferred over one that avoids it. Then the PDF order: severe miles, high miles,
    average risk, travel time. Values are rounded so float noise cannot decide a tie.
    """
    s = c.summary
    return (
        round(s.miles(Level.NO_TRAVEL), 1),
        round(s.miles(Level.SEVERE), 1),
        round(s.miles(Level.HIGH), 1),
        round(s.avg_risk, 2),
        round(c.duration_s),
    )


def rank(candidates: Sequence[Candidate]) -> list[Candidate]:
    return sorted(candidates, key=sort_key)


_CRITERIA = (
    ("no-travel miles", lambda s: s.miles(Level.NO_TRAVEL), "{:.0f}"),
    ("severe miles", lambda s: s.miles(Level.SEVERE), "{:.0f}"),
    ("high-risk miles", lambda s: s.miles(Level.HIGH), "{:.0f}"),
    ("average risk", lambda s: s.avg_risk, "{:.2f}"),
)


def explain(best: Candidate, others: Sequence[Candidate], names: dict[str, str]) -> list[str]:
    """Plain-language reason the winner beat the runner-up, following the decision order."""
    if not others:
        return ["Only one route available."]
    runner = others[0]
    rn = names.get(runner.route_id, runner.route_id)
    for label, fn, fmt in _CRITERIA:
        a, b = fn(best.summary), fn(runner.summary)
        if a < b and fmt.format(a) != fmt.format(b):
            word = "Lower" if label == "average risk" else "Fewer"
            return [f"{word} {label}: {fmt.format(a)} vs {fmt.format(b)} on {rn}."]
    saved = round(runner.duration_s - best.duration_s)
    if saved > 0:
        return [f"Equivalent weather risk; {saved // 60} min faster than {rn}."]
    return ["Weather risk and travel time are equivalent across routes."]
