"""Pass/fail test matrix for Stage C3a: resource readiness rules."""
from datetime import datetime
import pytest

from app.services.data_service import _shortages
from module2.rules.resources import (
    CREW_POOL_EXCEEDED,
    CREW_SHORT,
    DEPT_UNAVAILABLE,
    MACHINE_UNAVAILABLE,
    MATERIAL_UNAVAILABLE,
    MULTIPLE_SHORTAGES,
    RESOURCE_READY,
    TASK_EXCLUDED,
    TOWER_WAGON_UNAVAILABLE,
    check_crew_pool,
    check_task_resources,
    list_shortages,
    partition_by_resources,
)


def _task(
    task_id="T-1",
    dept="Engineering",
    severity="High",
    crew_gap=0,
    crew_available=4,
    required_crew=4,
    material_available=True,
    machine_available=True,
    tower_wagon_required=False,
    tower_wagon_available=True,
):
    return {
        "task_id": task_id,
        "department": dept,
        "labels": {"severity": severity},
        "readiness": {
            "crew_gap": crew_gap,
            "crew_available": crew_available,
            "required_crew": required_crew,
            "material_available": material_available,
            "machine_available": machine_available,
            "tower_wagon_required": tower_wagon_required,
            "tower_wagon_available": tower_wagon_available,
        },
    }


@pytest.mark.parametrize(
    "kwargs,expected_ok,expected_code",
    [
        ({}, True, RESOURCE_READY),
        ({"crew_gap": 2}, False, CREW_SHORT),
        ({"crew_gap": None, "crew_available": 2, "required_crew": 5}, False, CREW_SHORT),
        ({"material_available": False}, False, MATERIAL_UNAVAILABLE),
        ({"machine_available": False}, False, MACHINE_UNAVAILABLE),
        ({"tower_wagon_required": True, "tower_wagon_available": False}, False, TOWER_WAGON_UNAVAILABLE),
        ({"tower_wagon_required": False, "tower_wagon_available": False}, True, RESOURCE_READY),
        ({"crew_gap": 1, "material_available": False}, False, MULTIPLE_SHORTAGES),
    ],
    ids=[
        "all ready",
        "crew gap > 0",
        "crew_available < required_crew when crew_gap is None",
        "material unavailable",
        "machine unavailable",
        "tower wagon required and unavailable",
        "tower wagon not required -> ignored",
        "multiple shortages",
    ],
)
def test_resource_matrix(kwargs, expected_ok, expected_code):
    res = check_task_resources(_task(**kwargs))
    assert res.ok is expected_ok
    assert res.code == expected_code


def test_exclusions_override_readiness():
    ready_task = _task(task_id="T-99", dept="S&T")
    r1 = check_task_resources(ready_task, excluded_ids={"T-99"})
    assert not r1.ok and r1.code == TASK_EXCLUDED

    r2 = check_task_resources(ready_task, excluded_depts={"S&T"})
    assert not r2.ok and r2.code == DEPT_UNAVAILABLE


def test_partition_by_resources_separates_ready_and_deferred():
    tasks = [
        _task(task_id="T-1", dept="Engineering"),
        _task(task_id="T-2", dept="S&T", crew_gap=1),
        _task(task_id="T-3", dept="TRD", material_available=False, machine_available=False),
        _task(task_id="T-4", dept="Engineering"),
    ]
    part = partition_by_resources(tasks, excluded_ids={"T-4"})
    assert not part.ok
    assert [t["task_id"] for t in part.ready] == ["T-1"]
    assert [(d.task_id, d.code) for d in part.deferred] == [
        ("T-2", CREW_SHORT),
        ("T-3", MULTIPLE_SHORTAGES),
        ("T-4", TASK_EXCLUDED),
    ]


def test_crew_pool_check():
    bundle = [_task(task_id="T-1", required_crew=4), _task(task_id="T-2", required_crew=3)]
    assert check_crew_pool(bundle, 7).ok
    res = check_crew_pool(bundle, 6)
    assert not res.ok and res.code == CREW_POOL_EXCEEDED
    assert check_crew_pool(bundle, None).ok


def test_parity_with_data_service_shortages():
    cases = [
        _task(),
        _task(crew_gap=3),
        _task(material_available=False),
        _task(machine_available=False),
        _task(tower_wagon_required=True, tower_wagon_available=False),
        _task(crew_gap=2, material_available=False, machine_available=False),
    ]
    for t in cases:
        assert list_shortages(t) == _shortages(t["readiness"])
