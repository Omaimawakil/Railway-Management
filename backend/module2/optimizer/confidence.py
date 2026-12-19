"""
Stage E: confidence-aware block buffer sizing.

Combines:
1. ML overrun probability (`predict_overrun`)
2. ML repair-duration prediction interval width (`[lower, upper]` from `predict_duration`)
3. Optional replanning `extra_buffer` (e.g. from `higher_overrun_risk` trigger)

A wider duration range (lower prediction confidence) produces a larger overrun buffer,
which allocates a bigger maintenance block to protect against overruns.
"""
import math
from typing import Sequence

from module2.config.settings import MAX_BUFFER_MIN, MIN_BUFFER_MIN


def _round_up(minutes: float, step: int = 5) -> int:
    return int(math.ceil(minutes / step) * step)


def bundle_uncertainty_spread(bundle: Sequence[dict]) -> float:
    """Combined upper-tail uncertainty (minutes) across tasks in a bundle via root-sum-of-squares."""
    if not bundle:
        return 0.0
    sq_sum = 0.0
    for task in bundle:
        est = task.get("est") or {}
        pts = float(est.get("minutes") or 30.0)
        lo = float(est.get("lower") if est.get("lower") is not None else pts)
        hi = float(est.get("upper") if est.get("upper") is not None else pts)
        upper_tail = max(0.0, hi - pts)
        half_width = max(0.0, (hi - lo) / 2.0)
        sq_sum += max(upper_tail, half_width) ** 2
    return round(math.sqrt(sq_sum), 2)


def compute_confidence_buffer(
    bundle: Sequence[dict],
    overrun_prob: float,
    extra_buffer: int = 0,
) -> dict:
    """Return buffer_minutes, residual_risk, uncertainty_spread_min, and duration_confidence_pct."""
    p = min(1.0, max(0.0, float(overrun_prob)))
    spread = bundle_uncertainty_spread(bundle)

    risk_component = (MAX_BUFFER_MIN - MIN_BUFFER_MIN) * 0.65 * p
    uncertainty_component = 0.45 * spread
    raw = MIN_BUFFER_MIN + risk_component + uncertainty_component + max(0, int(extra_buffer))

    cap = MAX_BUFFER_MIN + max(0, int(extra_buffer))
    buffer_min = min(cap, max(MIN_BUFFER_MIN, _round_up(raw)))

    total_pts = sum(max(1.0, float((t.get("est") or {}).get("minutes") or 30.0)) for t in bundle)
    weighted_conf = sum(
        float((t.get("est") or {}).get("confidence_pct") or 75.0)
        * max(1.0, float((t.get("est") or {}).get("minutes") or 30.0))
        for t in bundle
    ) / max(1.0, total_pts)

    coverage = min(1.0, buffer_min / max(1.0, float(MAX_BUFFER_MIN)))
    residual = max(0.05, round(p * (1.0 - 0.85 * coverage), 3))

    return {
        "buffer_minutes": int(buffer_min),
        "residual_risk": residual,
        "uncertainty_spread_min": spread,
        "duration_confidence_pct": round(weighted_conf, 1),
    }
