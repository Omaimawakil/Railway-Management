"""
Standalone traffic & planning-exception helpers for Module 2.

Moved from app/services/rule_planner.py so Module 2 has zero runtime dependency
on app/ while keeping the exact same PlanningError, impact_label, and window_traffic behaviour.
"""
from datetime import datetime, timedelta
from typing import Tuple

from module2.config.settings import IMPACT_LOW_MAX, IMPACT_MEDIUM_MAX


class PlanningError(Exception):
    """Nothing can be planned with the given data/constraints (mapped to HTTP 409)."""

    def __init__(self, message: str, details=None):
        super().__init__(message)
        self.message = message
        self.details = details


def window_traffic(profile: dict, start: datetime, minutes: int) -> Tuple[float, float]:
    """Return (average traffic factor, expected trains) over [start, start + minutes)."""
    end = start + timedelta(minutes=minutes)
    cur, factor_min, trains = start, 0.0, 0.0
    while cur < end:
        nxt = min(end, cur.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
        m = (nxt - cur).total_seconds() / 60
        factor_min += profile["factor"][cur.hour] * m
        trains += profile["trains_per_hour"][cur.hour] * m / 60
        cur = nxt
    return factor_min / minutes, trains


def impact_label(index: float) -> str:
    """Map numeric traffic impact index (0-100) to Low / Medium / High."""
    return "Low" if index <= IMPACT_LOW_MAX else "Medium" if index <= IMPACT_MEDIUM_MAX else "High"
