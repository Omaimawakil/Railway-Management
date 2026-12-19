"""End-to-end planner tests: /api/optimize, /api/plans, /api/replan. Slow (~2 min on the mock database)."""
import datetime as dt
import os

import pytest

from app.services import rule_planner as RP

pytestmark = pytest.mark.slow

BODY = {
    "section_id": "JH-RNC-004",
    "planning_horizon": "Weekly",
    "departments": ["Engineering", "S&T", "TRD"],
    "start_date": "2026-09-21",
    "end_date": "2026-09-28",
    "objective": "maximize_maintenance_value",
}
START, END = dt.datetime(2026, 9, 21), dt.datetime(2026, 9, 28)


def when(s):
    return dt.datetime.fromisoformat(s)


@pytest.fixture(scope="module")
def plan(client, auth):
    r = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- access and validation
def test_optimize_needs_login_and_the_right_role(client, auth):
    assert client.post("/api/optimize", json=BODY).status_code == 401
    assert client.post("/api/optimize", json=BODY, headers=auth["viewer"]).status_code == 403
    assert client.post("/api/optimize", json=BODY, headers=auth["eng"]).status_code == 403


@pytest.mark.parametrize("change,code", [
    ({"end_date": "2026-09-20"}, 400),                 # ends before it starts
    ({"end_date": "2026-11-30"}, 400),                 # longer than 31 days
    ({"departments": []}, 400),
    ({"departments": ["Catering"]}, 400),
    ({"planning_horizon": "Yearly"}, 400),
    ({"objective": "cheapest"}, 400),
    ({"section_id": "NOPE"}, 404),
])
def test_optimize_rejects_bad_input(client, auth, change, code):
    r = client.post("/api/optimize", json={**BODY, **change}, headers=auth["planner"])
    assert r.status_code == code, r.text


def test_missing_start_date_is_rejected(client, auth):
    body = {k: v for k, v in BODY.items() if k != "start_date"}
    assert client.post("/api/optimize", json=body, headers=auth["planner"]).status_code == 400


# ---------------------------------------------------------------- the plan itself
def test_returns_three_distinct_plans(plan):
    assert plan["plan_id"].startswith("PLAN-") and plan["recommended"] == "A" and plan["status"] == "Generated"
    assert [p["label"] for p in plan["plans"]] == ["A", "B", "C"]
    windows = [(when(p["start"]), when(p["end"])) for p in plan["plans"]]
    gap = dt.timedelta(minutes=RP.MIN_SEPARATION_MIN)
    for i in range(3):
        for j in range(i + 1, 3):
            assert windows[i][1] + gap <= windows[j][0] or windows[j][1] + gap <= windows[i][0]
    a, c = plan["plans"][0], plan["plans"][2]
    assert [t["task_id"] for t in c["tasks"]] != [t["task_id"] for t in a["tasks"]] or c["block_minutes"] != a["block_minutes"]


def test_windows_stay_inside_the_requested_period(plan):
    assert all(START <= when(p["start"]) < when(p["end"]) <= END for p in plan["plans"])


def test_block_length_adds_up(plan):
    for p in plan["plans"]:
        floor = p["work_minutes"] + RP.SETUP_CLEARANCE_MIN + p["buffer_minutes"]
        assert floor <= p["block_minutes"] < floor + 5
        assert (when(p["end"]) - when(p["start"])).total_seconds() / 60 == p["block_minutes"]


def test_each_plan_explains_itself(plan):
    for p in plan["plans"]:
        assert p["impact"] == RP.impact_label(p["impact_index"])
        assert 85 <= p["confidence_pct"] <= 100
        assert len(p["reasons"]) >= 4 and p["tasks"]
        assert [t["sequence"] for t in p["tasks"]] == list(range(1, len(p["tasks"]) + 1))
    expected_method = "ML + CP-SAT" if os.getenv("PLANNER_ENGINE", "rule").strip().lower() == "ml" else "Rule-based"
    assert plan["explanation"].startswith("Plan A") and expected_method in plan["method"]


def test_only_ready_open_tasks_are_planned_and_others_are_explained(client, auth, plan):
    for p in plan["plans"]:
        for t in p["tasks"]:
            task = client.get(f"/api/tasks/{t['task_id']}", headers=auth["planner"]).json()
            r = task["readiness"]
            assert (r.get("crew_gap") or 0) == 0
            assert r.get("material_available") is not False and r.get("machine_available") is not False
            assert task.get("task_status") in (None, "Pending", "In Progress")
    assert plan["deferred_tasks"] and all(d["reason"] for d in plan["deferred_tasks"])


def test_department_filter_limits_the_plan(client, auth):
    r = client.post("/api/optimize", json={**BODY, "departments": ["S&T"]}, headers=auth["planner"])
    assert r.status_code == 200
    body = r.json()
    assert all(t["department"] == "S&T" for p in body["plans"] for t in p["tasks"])
    assert body["plans"][0]["block_type"] == "Signal Disconnection"


def test_a_horizon_too_short_for_any_block_is_a_controlled_409(client, auth):
    r = client.post("/api/optimize", json={**BODY, "start_date": "2026-09-21T00:00:00", "end_date": "2026-09-21T01:00:00"},
                    headers=auth["planner"])
    assert r.status_code == 409 and "No window" in r.json()["error"]["message"]


# ---------------------------------------------------------------- saved plans
def test_plan_is_saved_and_reloadable(client, auth, plan):
    again = client.get(f"/api/plans/{plan['plan_id']}", headers=auth["viewer"])
    assert again.status_code == 200 and again.json()["plans"][0]["start"] == plan["plans"][0]["start"]
    listing = client.get("/api/plans?section_id=JH-RNC-004", headers=auth["planner"]).json()
    assert plan["plan_id"] in [p["plan_id"] for p in listing]


def test_missing_or_protected_plan_routes(client, auth, plan):
    assert client.get("/api/plans/FAKE", headers=auth["planner"]).status_code == 404
    assert client.get(f"/api/plans/{plan['plan_id']}").status_code == 401
    assert client.get("/api/plans?status=banana", headers=auth["planner"]).status_code == 400


# ---------------------------------------------------------------- replanning
def test_replan_rejects_bad_requests(client, auth, plan):
    pid = plan["plan_id"]
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "late_train"}, headers=auth["viewer"]).status_code == 403
    assert client.post("/api/replan", json={"plan_id": "FAKE", "trigger": "late_train"}, headers=auth["planner"]).status_code == 404
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "emergency_task"}, headers=auth["planner"]).status_code == 400
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "resource_unavailable"}, headers=auth["planner"]).status_code == 400
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "coffee_break"}, headers=auth["planner"]).status_code == 400
    same = {"plan_id": pid, "trigger": "late_train", "blocked_start": "2026-09-21T10:00:00", "blocked_end": "2026-09-21T10:00:00"}
    assert client.post("/api/replan", json=same, headers=auth["planner"]).status_code == 400


def test_replan_chain_keeps_earlier_constraints(client, auth, plan):
    # 1. a late train blocks Plan A's window
    r = client.post("/api/replan", json={"plan_id": plan["plan_id"], "trigger": "late_train"}, headers=auth["planner"])
    assert r.status_code == 200, r.text
    one = r.json()
    old_a, new_a = plan["plans"][0], one["plans"][0]
    assert not (when(new_a["start"]) < when(old_a["end"]) and when(old_a["start"]) < when(new_a["end"]))
    assert one["replanned_from"] == plan["plan_id"] and one["trigger"] == "late_train" and one["changes"]
    assert client.get(f"/api/plans/{plan['plan_id']}", headers=auth["planner"]).json()["status"] == "Superseded"
    assert client.get(f"/api/plans/{one['plan_id']}", headers=auth["planner"]).json()["changes"] == one["changes"]
    assert client.post("/api/replan", json={"plan_id": plan["plan_id"], "trigger": "late_train"},
                       headers=auth["planner"]).status_code == 409          # already replanned

    # 2. the first task's resources become unavailable
    anchor = one["plans"][0]["tasks"][0]["task_id"]
    r = client.post("/api/replan", json={"plan_id": one["plan_id"], "trigger": "resource_unavailable", "task_id": anchor},
                    headers=auth["planner"])
    assert r.status_code == 200, r.text
    two = r.json()
    assert anchor not in [t["task_id"] for p in two["plans"] for t in p["tasks"]]
    assert anchor in two["constraints"]["excluded_task_ids"] and len(two["constraints"]["blocked_windows"]) == 1
    assert any(d["task_id"] == anchor and "excluded" in d["reason"] for d in two["deferred_tasks"])

    # 3. overrun risk goes up: more buffer
    r = client.post("/api/replan", json={"plan_id": two["plan_id"], "trigger": "higher_overrun_risk", "extra_buffer_min": 20},
                    headers=auth["planner"])
    assert r.status_code == 200, r.text
    three = r.json()
    assert three["plans"][0]["buffer_minutes"] == two["plans"][0]["buffer_minutes"] + 20
    assert three["plans"][0]["block_minutes"] > two["plans"][0]["block_minutes"]

    # 4. emergency task: a ready, non-critical Engineering task in this section
    tasks = client.get("/api/tasks?section_id=JH-RNC-004&limit=300", headers=auth["planner"]).json()

    def ready(t):
        r = t["readiness"]
        return (r.get("crew_gap") or 0) == 0 and r.get("material_available") is not False and r.get("machine_available") is not False

    candidates = [t for t in tasks if t["labels"]["maintenance_required"] and t["labels"]["severity"] != "Critical"
                  and t["department"] == "Engineering" and ready(t) and t.get("task_status") in (None, "Pending")]
    not_ready = [t for t in tasks if t["labels"]["maintenance_required"] and (t["readiness"].get("crew_gap") or 0) > 0]
    assert candidates and not_ready

    r = client.post("/api/replan", json={"plan_id": three["plan_id"], "trigger": "emergency_task", "task_id": candidates[0]["task_id"]},
                    headers=auth["planner"])
    assert r.status_code == 200, r.text
    four = r.json()
    assert candidates[0]["task_id"] in [t["task_id"] for t in four["plans"][0]["tasks"]]
    assert four["constraints"]["extra_buffer_min"] == 20 and len(four["constraints"]["blocked_windows"]) == 1

    # 5. emergency tasks that cannot be planned give controlled errors
    pid = four["plan_id"]
    r = client.post("/api/replan", json={"plan_id": pid, "trigger": "emergency_task", "task_id": not_ready[0]["task_id"]}, headers=auth["planner"])
    assert r.status_code == 409 and "not ready" in r.json()["error"]["message"]
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "emergency_task", "task_id": "NOPE"}, headers=auth["planner"]).status_code == 404
    assert client.post("/api/replan", json={"plan_id": pid, "trigger": "emergency_task", "task_id": "TMS-JH-00001"}, headers=auth["planner"]).status_code == 400

    # 6. blocking the whole period leaves nothing to plan
    r = client.post("/api/replan", json={"plan_id": pid, "trigger": "late_train", "blocked_start": "2026-09-20T00:00:00",
                                         "blocked_end": "2026-09-29T00:00:00"}, headers=auth["planner"])
    assert r.status_code == 409 and "No window" in r.json()["error"]["message"]


def test_replan_overdue_priority_validation_and_missing_task_404(client, auth):
    fresh = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert fresh.status_code == 200, fresh.text
    pid = fresh.json()["plan_id"]

    # missing task_id -> 400
    r = client.post("/api/replan", json={"plan_id": pid, "trigger": "overdue_priority"}, headers=auth["planner"])
    assert r.status_code == 400, r.text

    # nonexistent task_id -> 404 (for both overdue_priority and resource_unavailable)
    r = client.post("/api/replan", json={"plan_id": pid, "trigger": "overdue_priority", "task_id": "NOPE"},
                    headers=auth["planner"])
    assert r.status_code == 404, r.text

    r = client.post("/api/replan", json={"plan_id": pid, "trigger": "resource_unavailable", "task_id": "NOPE"},
                    headers=auth["planner"])
    assert r.status_code == 404, r.text


def test_replan_overdue_priority_succeeds(client, auth):
    fresh = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert fresh.status_code == 200, fresh.text
    pid = fresh.json()["plan_id"]

    tasks = client.get("/api/tasks?section_id=JH-RNC-004&limit=300", headers=auth["planner"]).json()
    open_task = next(
        t for t in tasks
        if t["labels"]["maintenance_required"] and t.get("task_status") in (None, "Pending")
    )
    r = client.post(
        "/api/replan",
        json={"plan_id": pid, "trigger": "overdue_priority", "task_id": open_task["task_id"]},
        headers=auth["planner"],
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["trigger"] == "overdue_priority"
    assert body["replanned_from"] == pid
    assert open_task["task_id"] in body["constraints"]["priority_overrides"]


def test_replan_forced_task_ids_accumulate_and_dedupe(client, auth):
    fresh = client.post("/api/optimize", json={**BODY, "departments": ["Engineering"]}, headers=auth["planner"])
    assert fresh.status_code == 200, fresh.text
    p0 = fresh.json()
    plan_a_ids = {t["task_id"] for t in p0["plans"][0]["tasks"]}

    tasks = client.get("/api/tasks?section_id=JH-RNC-004&department=Engineering&limit=300", headers=auth["planner"]).json()

    def ready_short(t):
        r = t["readiness"]
        return (
            t["labels"]["maintenance_required"]
            and t.get("task_status") in (None, "Pending")
            and (r.get("crew_gap") or 0) == 0
            and r.get("material_available") is not False
            and r.get("machine_available") is not False
            and (t["asset"].get("defect_type") == "Track Geometry")
        )

    candidates = [t for t in tasks if ready_short(t) and t["task_id"] not in plan_a_ids]
    if len(candidates) < 2:
        candidates = [t for t in tasks if ready_short(t)]
    assert len(candidates) >= 2
    t1, t2 = candidates[0]["task_id"], candidates[1]["task_id"]

    r1 = client.post("/api/replan", json={"plan_id": p0["plan_id"], "trigger": "emergency_task", "task_id": t1},
                     headers=auth["planner"])
    assert r1.status_code == 200, r1.text
    p1 = r1.json()
    assert p1["constraints"]["forced_task_ids"] == [t1]

    r2 = client.post("/api/replan", json={"plan_id": p1["plan_id"], "trigger": "emergency_task", "task_id": t2},
                     headers=auth["planner"])
    assert r2.status_code == 200, r2.text
    p2 = r2.json()
    assert p2["constraints"]["forced_task_ids"] == [t1, t2]
    p2_a_ids = {t["task_id"] for t in p2["plans"][0]["tasks"]}
    assert t1 in p2_a_ids and t2 in p2_a_ids

    # Re-forcing t1 preserves order and dedupes
    r3 = client.post("/api/replan", json={"plan_id": p2["plan_id"], "trigger": "emergency_task", "task_id": t1},
                     headers=auth["planner"])
    assert r3.status_code == 200, r3.text
    assert r3.json()["constraints"]["forced_task_ids"] == [t1, t2]


def test_replan_changes_are_informative(client, auth):
    fresh = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert fresh.status_code == 200, fresh.text
    p0 = fresh.json()
    plan_a_ids = {t["task_id"] for t in p0["plans"][0]["tasks"]}

    tasks = client.get("/api/tasks?section_id=JH-RNC-004&limit=300", headers=auth["planner"]).json()

    def is_ready(t):
        r = t["readiness"]
        return (r.get("crew_gap") or 0) == 0 and r.get("material_available") is not False and r.get("machine_available") is not False

    # 1. Moved into Plan A
    candidate = next(
        t for t in tasks
        if t["labels"]["maintenance_required"] and t.get("task_status") in (None, "Pending")
        and is_ready(t) and t["department"] == "Engineering" and t["task_id"] not in plan_a_ids
    )
    r_in = client.post("/api/replan", json={"plan_id": p0["plan_id"], "trigger": "emergency_task", "task_id": candidate["task_id"]},
                       headers=auth["planner"])
    assert r_in.status_code == 200, r_in.text
    p1 = r_in.json()
    assert any(f"{candidate['task_id']} moved into Plan A" in c for c in p1["changes"])
    assert "Plan A window is unchanged" not in p1["changes"]

    # 2. Not ready with a specific reason
    not_ready = next(
        t for t in tasks
        if t["labels"]["maintenance_required"] and t.get("task_status") in (None, "Pending")
        and (t["readiness"].get("crew_gap") or 0) > 0
    )
    r_nr = client.post("/api/replan", json={"plan_id": p1["plan_id"], "trigger": "overdue_priority", "task_id": not_ready["task_id"]},
                       headers=auth["planner"])
    assert r_nr.status_code == 200, r_nr.text
    p2 = r_nr.json()
    assert any(f"{not_ready['task_id']} not scheduled:" in c and "crew" in c.lower() for c in p2["changes"])

    # 3. Unchanged when a non-overlapping blocked window is passed
    p2_a_start = when(p2["plans"][0]["start"])
    if p2_a_start.date() == dt.date(2026, 9, 21):
        b_start, b_end = "2026-09-27T23:00:00", "2026-09-27T23:30:00"
    else:
        b_start, b_end = "2026-09-21T00:00:00", "2026-09-21T00:30:00"
    r_unch = client.post(
        "/api/replan",
        json={"plan_id": p2["plan_id"], "trigger": "late_train", "blocked_start": b_start, "blocked_end": b_end},
        headers=auth["planner"],
    )
    assert r_unch.status_code == 200, r_unch.text
    assert r_unch.json()["changes"] == ["Plan A window is unchanged"]


def test_unknown_ids_return_404(client, auth):
    r_task = client.get("/api/tasks/UNKNOWN-TASK-999", headers=auth["planner"])
    assert r_task.status_code == 404 and "not found" in r_task.json()["error"]["message"].lower()

    r_plan = client.get("/api/plans/UNKNOWN-PLAN-999", headers=auth["planner"])
    assert r_plan.status_code == 404 and "not found" in r_plan.json()["error"]["message"].lower()

    r_replan_plan = client.post("/api/replan", json={"plan_id": "UNKNOWN-PLAN-999", "trigger": "late_train"},
                                headers=auth["planner"])
    assert r_replan_plan.status_code == 404 and "not found" in r_replan_plan.json()["error"]["message"].lower()

    fresh = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert fresh.status_code == 200
    r_replan_task = client.post(
        "/api/replan",
        json={"plan_id": fresh.json()["plan_id"], "trigger": "emergency_task", "task_id": "UNKNOWN-TASK-999"},
        headers=auth["planner"],
    )
    assert r_replan_task.status_code == 404 and "not found" in r_replan_task.json()["error"]["message"].lower()


def test_missing_models_dir_falls_back_to_rule_engine(client, auth, monkeypatch, tmp_path, caplog):
    from module2.config import settings as S

    monkeypatch.setenv("PLANNER_ENGINE", "ml")
    monkeypatch.setattr(S, "MODELS_DIR", tmp_path / "missing_models")

    with caplog.at_level("WARNING"):
        r_opt = client.post("/api/optimize", json=BODY, headers=auth["planner"])
    assert r_opt.status_code == 200, r_opt.text
    opt_body = r_opt.json()
    assert len(opt_body["plans"]) == 3
    assert "Rule-based" in opt_body["method"] and "ML + CP-SAT" not in opt_body["method"]
    assert any("rule-based" in w.lower() and "model" in w.lower() for w in opt_body["warnings"])
    assert any(rec.levelname == "WARNING" for rec in caplog.records)

    caplog.clear()
    with caplog.at_level("WARNING"):
        r_rep = client.post(
            "/api/replan",
            json={"plan_id": opt_body["plan_id"], "trigger": "higher_overrun_risk", "extra_buffer_min": 15},
            headers=auth["planner"],
        )
    assert r_rep.status_code == 200, r_rep.text
    rep_body = r_rep.json()
    assert len(rep_body["plans"]) == 3
    assert "Rule-based" in rep_body["method"] and "ML + CP-SAT" not in rep_body["method"]
    assert any("rule-based" in w.lower() and "model" in w.lower() for w in rep_body["warnings"])
    assert any(rec.levelname == "WARNING" for rec in caplog.records)
