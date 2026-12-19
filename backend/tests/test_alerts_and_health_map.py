import pytest


@pytest.fixture(scope="module")
def refreshed(client, auth):
    first = client.post("/api/alerts/refresh", headers=auth["planner"])
    assert first.status_code == 200
    return first.json()


def test_alerts_start_empty_then_refresh_creates_them(client, auth, refreshed):
    assert refreshed["created"] > 2800 and refreshed["active_total"] == refreshed["created"]


def test_refresh_is_idempotent(client, auth, refreshed):
    again = client.post("/api/alerts/refresh", headers=auth["admin"]).json()
    assert again["created"] == 0 and again["active_total"] == refreshed["active_total"]


def test_refresh_is_restricted(client, auth, refreshed):
    assert client.post("/api/alerts/refresh", headers=auth["viewer"]).status_code == 403
    assert client.post("/api/alerts/refresh", headers=auth["eng"]).status_code == 403
    assert client.post("/api/alerts/refresh").status_code == 401


def test_alert_list_order_filters_and_paging(client, auth, refreshed):
    items = client.get("/api/alerts?limit=500", headers=auth["planner"]).json()
    assert len(items) == 500 and items[0]["severity"] == "Critical"
    assert all(a["status"] == "Open" for a in items)
    assert (items[0]["risk_score"] or 0) >= (items[100]["risk_score"] or 0)
    blocks = client.get("/api/alerts?alert_type=Block Overrun&limit=500", headers=auth["planner"]).json()
    assert 150 < len(blocks) < 260 and all(a["alert_type"] == "Block Overrun" for a in blocks)
    assert client.get("/api/alerts?limit=1000", headers=auth["planner"]).status_code in (400, 422)
    assert client.get("/api/alerts?status=banana", headers=auth["planner"]).status_code in (400, 422)
    assert client.get("/api/alerts?section_id=NOPE", headers=auth["planner"]).status_code == 404


def test_department_user_only_sees_own_alerts(client, auth, refreshed):
    mine = client.get("/api/alerts?alert_type=Critical Overdue Task&limit=500", headers=auth["eng"]).json()
    assert mine and all("Engineering" in a["departments"] for a in mine)
    assert client.get("/api/alerts", headers=auth["nodept"]).status_code == 403


def test_acknowledge_then_resolve_lifecycle(client, auth, refreshed):
    alerts = client.get("/api/alerts?alert_type=Critical Overdue Task&limit=500", headers=auth["planner"]).json()
    target = next(a for a in alerts if "S&T" in a["departments"])
    aid, task_id = target["alert_id"], target["reference_id"]

    assert client.post(f"/api/alerts/{aid}/acknowledge", headers=auth["eng"]).status_code == 403      # other department
    assert client.post(f"/api/alerts/{aid}/acknowledge", headers=auth["viewer"]).status_code == 403
    assert client.post("/api/alerts/NOPE/acknowledge", headers=auth["planner"]).status_code == 404

    acked = client.post(f"/api/alerts/{aid}/acknowledge", headers=auth["st"]).json()
    assert acked["status"] == "Acknowledged" and acked["acknowledged_by"] and acked["acknowledged_at"]
    assert client.post(f"/api/alerts/{aid}/acknowledge", headers=auth["planner"]).json()["status"] == "Acknowledged"
    assert [a["alert_id"] for a in client.get("/api/alerts?status=Acknowledged", headers=auth["planner"]).json()] == [aid]

    # completing the task resolves its alert
    assert client.patch(f"/api/tasks/{task_id}/status", json={"status": "Completed"}, headers=auth["st"]).status_code == 200
    resolved = client.get("/api/alerts?status=Resolved", headers=auth["planner"]).json()
    assert [a["alert_id"] for a in resolved] == [aid] and resolved[0]["resolved_at"]
    assert client.post(f"/api/alerts/{aid}/acknowledge", headers=auth["planner"]).status_code == 409
    assert client.post("/api/alerts/refresh", headers=auth["planner"]).json()["created"] == 0   # not re-created
    client.patch(f"/api/tasks/{task_id}/status", json={"status": "Pending"}, headers=auth["admin"])


def test_health_map_shape_and_order(client, auth):
    body = client.get("/api/health-map", headers=auth["viewer"]).json()
    assert len(body["sections"]) == 52 and sum(body["summary"].values()) == 52
    idx = [s["risk_index"] for s in body["sections"]]
    assert idx == sorted(idx, reverse=True)
    first = body["sections"][0]
    for key in ("section_id", "status", "risk_index", "open_tasks", "critical_open", "overdue_open",
                "origin_geo", "block_overrun_rate_pct", "resource_readiness_pct"):
        assert key in first
    assert len([k for k, v in body["summary"].items() if v]) >= 3     # statuses are spread out
    assert "simulated" in body["method"].lower()


def test_health_map_filters(client, auth):
    ranchi = client.get("/api/health-map?division=Ranchi", headers=auth["planner"]).json()["sections"]
    assert len(ranchi) == 10 and all(s["division"] == "Ranchi" for s in ranchi)
    risky = client.get("/api/health-map?status=At Risk", headers=auth["planner"])
    assert all(s["status"] == "At Risk" for s in risky.json()["sections"])
    assert client.get("/api/health-map?status=banana", headers=auth["planner"]).status_code in (400, 422)
    own = client.get("/api/health-map", headers=auth["eng"]).json()
    everyone = client.get("/api/health-map", headers=auth["planner"]).json()
    assert sum(s["open_tasks"] for s in own["sections"]) < sum(s["open_tasks"] for s in everyone["sections"])
    assert client.get("/api/health-map").status_code == 401
