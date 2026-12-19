"""Pass/fail test matrix for Stage C3b: corridor & time-window conflict rules."""
from datetime import datetime, timedelta
import pytest

from module2.rules.corridor import (
    ADJACENT_SECTION_CONFLICT,
    BLOCKED_WINDOW_OVERLAP,
    CORRIDOR_OK,
    INSUFFICIENT_SEPARATION,
    OUTSIDE_HORIZON,
    SAME_SECTION_OVERLAP,
    WINDOW_INVALID,
    check_corridor_schedule,
    check_window,
    windows_overlap,
)

T0 = datetime(2026, 3, 10, 8, 0)


def _h(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


@pytest.mark.parametrize(
    "s1,e1,s2,e2,expected",
    [
        (_h(0), _h(2), _h(1), _h(3), True),
        (_h(0), _h(2), _h(2), _h(4), False),  # touching endpoints do not overlap
        (_h(2), _h(4), _h(0), _h(2), False),
        (_h(0), _h(5), _h(1), _h(2), True),   # nested
    ],
)
def test_windows_overlap(s1, e1, s2, e2, expected):
    assert windows_overlap(s1, e1, s2, e2) is expected


def test_invalid_and_horizon_bounds():
    r_bad = check_window(_h(3), _h(3))
    assert not r_bad.ok and r_bad.code == WINDOW_INVALID

    r_early = check_window(_h(0), _h(2), horizon_start=_h(1), horizon_end=_h(10))
    assert not r_early.ok and r_early.code == OUTSIDE_HORIZON

    r_late = check_window(_h(8), _h(11), horizon_start=_h(1), horizon_end=_h(10))
    assert not r_late.ok and r_late.code == OUTSIDE_HORIZON

    r_ok = check_window(_h(1), _h(10), horizon_start=_h(1), horizon_end=_h(10))
    assert r_ok.ok and r_ok.code == CORRIDOR_OK


def test_blocked_window_conflict():
    blocked = [{"start": _h(2), "end": _h(4)}]
    r_hit = check_window(_h(3), _h(5), blocked_windows=blocked)
    assert not r_hit.ok and r_hit.code == BLOCKED_WINDOW_OVERLAP

    r_touch = check_window(_h(4), _h(6), blocked_windows=blocked)
    assert r_touch.ok and r_touch.code == CORRIDOR_OK


def test_separation_and_same_section_overlap():
    existing = [(_h(2), _h(4))]
    r_overlap = check_window(_h(3), _h(5), existing_windows=existing, min_separation_min=180)
    assert not r_overlap.ok and r_overlap.code == SAME_SECTION_OVERLAP

    r_too_close = check_window(_h(5), _h(7), existing_windows=existing, min_separation_min=180)
    assert not r_too_close.ok and r_too_close.code == INSUFFICIENT_SEPARATION

    r_far_enough = check_window(_h(7), _h(9), existing_windows=existing, min_separation_min=180)
    assert r_far_enough.ok and r_far_enough.code == CORRIDOR_OK


def test_corridor_adjacent_section_conflict():
    active = [{"start": _h(2), "end": _h(4), "section_id": "SEC-02"}]
    r_adj = check_window(
        _h(3), _h(5),
        section_id="SEC-01",
        adjacent_sections=["SEC-02"],
        active_corridor_blocks=active,
    )
    assert not r_adj.ok and r_adj.code == ADJACENT_SECTION_CONFLICT

    # Non-adjacent section is allowed simultaneously
    r_far_sec = check_window(
        _h(3), _h(5),
        section_id="SEC-01",
        adjacent_sections=["SEC-03"],
        active_corridor_blocks=active,
    )
    assert r_far_sec.ok and r_far_sec.code == CORRIDOR_OK


def test_corridor_schedule_plan_abc_separation():
    plan_abc = [
        (_h(0), _h(2), "SEC-01"),
        (_h(5), _h(7), "SEC-01"),
        (_h(10), _h(12), "SEC-01"),
    ]
    assert check_corridor_schedule(plan_abc, min_separation_min=180).ok

    too_close = [
        (_h(0), _h(2), "SEC-01"),
        (_h(4), _h(6), "SEC-01"),
    ]
    res = check_corridor_schedule(too_close, min_separation_min=180)
    assert not res.ok and res.code == INSUFFICIENT_SEPARATION
