"""
Rule engine, chunk C3b: corridor & time-window conflicts.

Enforces hard possession rules on time windows:
1. Valid window (start < end) and optional horizon bounds.
2. No overlap with blocked windows (late trains, emergency blocks, occupied slots).
3. Minimum separation between planned blocks on the same section (default 180 min for Plan A/B/C).
4. No simultaneous overlap on the same section or adjacent corridor sections when supplied.

Pure Python. No database, no ML.
"""
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional, Sequence, Tuple, Union

from module2.rules.compatibility import RuleResult

# Result codes
CORRIDOR_OK = "CORRIDOR_OK"
WINDOW_INVALID = "WINDOW_INVALID"
OUTSIDE_HORIZON = "OUTSIDE_HORIZON"
BLOCKED_WINDOW_OVERLAP = "BLOCKED_WINDOW_OVERLAP"
INSUFFICIENT_SEPARATION = "INSUFFICIENT_SEPARATION"
SAME_SECTION_OVERLAP = "SAME_SECTION_OVERLAP"
ADJACENT_SECTION_CONFLICT = "ADJACENT_SECTION_CONFLICT"

DEFAULT_MIN_SEPARATION_MIN = 180

TimeLike = Union[datetime, str]


def _to_dt(value: TimeLike) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _extract_span(item: Any) -> Tuple[datetime, datetime, Optional[str]]:
    """Accept (start, end), (start, end, section_id), or {'start': ..., 'end': ..., 'section_id': ...}."""
    if isinstance(item, dict):
        return _to_dt(item["start"]), _to_dt(item["end"]), item.get("section_id")
    if len(item) >= 3:
        return _to_dt(item[0]), _to_dt(item[1]), item[2]
    return _to_dt(item[0]), _to_dt(item[1]), None


def windows_overlap(s1: TimeLike, e1: TimeLike, s2: TimeLike, e2: TimeLike) -> bool:
    """True when [s1, e1) and [s2, e2) share positive duration (touching endpoints do not overlap)."""
    a1, b1 = _to_dt(s1), _to_dt(e1)
    a2, b2 = _to_dt(s2), _to_dt(e2)
    return a1 < b2 and a2 < b1


def check_window(
    start: TimeLike,
    end: TimeLike,
    *,
    blocked_windows: Iterable[Any] = (),
    existing_windows: Iterable[Any] = (),
    min_separation_min: int = 0,
    horizon_start: Optional[TimeLike] = None,
    horizon_end: Optional[TimeLike] = None,
    section_id: Optional[str] = None,
    adjacent_sections: Iterable[str] = (),
    active_corridor_blocks: Iterable[Any] = (),
) -> RuleResult:
    """Validate a candidate maintenance window against horizon, blocked slots, separation, and corridor."""
    ws, we = _to_dt(start), _to_dt(end)
    if we <= ws:
        return RuleResult(False, WINDOW_INVALID, "window end must be strictly after start")

    if horizon_start is not None and ws < _to_dt(horizon_start):
        return RuleResult(False, OUTSIDE_HORIZON, "window starts before planning horizon")
    if horizon_end is not None and we > _to_dt(horizon_end):
        return RuleResult(False, OUTSIDE_HORIZON, "window ends after planning horizon")

    for bw in blocked_windows:
        bs, be, _ = _extract_span(bw)
        if windows_overlap(ws, we, bs, be):
            return RuleResult(
                False,
                BLOCKED_WINDOW_OVERLAP,
                f"window overlaps blocked slot {bs.isoformat()}..{be.isoformat()}",
            )

    gap = timedelta(minutes=min_separation_min)
    for ew in existing_windows:
        es, ee, _ = _extract_span(ew)
        if windows_overlap(ws, we, es, ee):
            return RuleResult(
                False,
                SAME_SECTION_OVERLAP,
                f"window overlaps existing block {es.isoformat()}..{ee.isoformat()}",
            )
        if min_separation_min > 0 and not (ws >= ee + gap or we <= es - gap):
            return RuleResult(
                False,
                INSUFFICIENT_SEPARATION,
                f"window is within {min_separation_min} min of existing block {es.isoformat()}..{ee.isoformat()}",
            )

    adj_set = set(adjacent_sections)
    for cb in active_corridor_blocks:
        cs, ce, c_sec = _extract_span(cb)
        if not windows_overlap(ws, we, cs, ce):
            continue
        if section_id is not None and c_sec == section_id:
            return RuleResult(
                False,
                SAME_SECTION_OVERLAP,
                f"section {section_id} already has an active block {cs.isoformat()}..{ce.isoformat()}",
            )
        if c_sec is not None and c_sec in adj_set:
            return RuleResult(
                False,
                ADJACENT_SECTION_CONFLICT,
                f"adjacent corridor section {c_sec} has an overlapping block {cs.isoformat()}..{ce.isoformat()}",
            )

    return RuleResult(True, CORRIDOR_OK, "window is clear of blocked slots and corridor conflicts")


def check_corridor_schedule(
    windows: Sequence[Any],
    *,
    min_separation_min: int = 0,
    blocked_windows: Iterable[Any] = (),
    horizon_start: Optional[TimeLike] = None,
    horizon_end: Optional[TimeLike] = None,
    adjacent_sections: Iterable[str] = (),
    active_corridor_blocks: Iterable[Any] = (),
) -> RuleResult:
    """Check a sequence of planned windows together (e.g. Plan A/B/C or multi-block schedule)."""
    seen: list = []
    for w in windows:
        ws, we, sec = _extract_span(w)
        res = check_window(
            ws,
            we,
            blocked_windows=blocked_windows,
            existing_windows=seen,
            min_separation_min=min_separation_min,
            horizon_start=horizon_start,
            horizon_end=horizon_end,
            section_id=sec,
            adjacent_sections=adjacent_sections,
            active_corridor_blocks=active_corridor_blocks,
        )
        if not res.ok:
            return res
        seen.append((ws, we, sec))
    return RuleResult(True, CORRIDOR_OK, f"all {len(windows)} window(s) satisfy corridor and separation rules")
