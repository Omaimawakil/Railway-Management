import pytest

TASK = "TMS-JH-00001"   # an Engineering task


def test_get_task_by_id(client, auth):
    r = client.get(f"/api/tasks/{TASK}", headers=auth["viewer"])
    assert r.status_code == 200 and r.json()["task_id"] == TASK


def test_unknown_task_is_404(client, auth):
    assert client.get("/api/tasks/FAKE-1", headers=auth["viewer"]).status_code == 404


def test_status_update_roundtrip(client, auth):
    r = client.patch(f"/api/tasks/{TASK}/status", json={"status": "In Progress"}, headers=auth["eng"])
    assert r.status_code == 200 and r.json()["new_status"] == "In Progress"
    assert client.get(f"/api/tasks/{TASK}", headers=auth["viewer"]).json()["task_status"] == "In Progress"
    client.patch(f"/api/tasks/{TASK}/status", json={"status": "Pending"}, headers=auth["admin"])


@pytest.mark.parametrize("bad", ["banana", "", "completed", 5])
def test_invalid_status_is_rejected(client, auth, bad):
    r = client.patch(f"/api/tasks/{TASK}/status", json={"status": bad}, headers=auth["eng"])
    assert r.status_code in (400, 422)


def test_status_update_permissions(client, auth):
    body = {"status": "Completed"}
    assert client.patch(f"/api/tasks/{TASK}/status", json=body, headers=auth["viewer"]).status_code == 403
    assert client.patch(f"/api/tasks/{TASK}/status", json=body, headers=auth["planner"]).status_code == 403
    assert client.patch(f"/api/tasks/{TASK}/status", json=body, headers=auth["st"]).status_code == 403  # other department
    assert client.patch(f"/api/tasks/{TASK}/status", json=body).status_code == 401
    assert client.patch("/api/tasks/NOPE/status", json=body, headers=auth["admin"]).status_code == 404
    assert client.get(f"/api/tasks/{TASK}", headers=auth["viewer"]).json().get("task_status") != "Completed"


def test_list_endpoints_are_paginated(client, auth):
    assert len(client.get("/api/tasks", headers=auth["planner"]).json()) == 100
    page = client.get("/api/tasks?limit=5&skip=5", headers=auth["planner"]).json()
    first = client.get("/api/tasks?limit=5", headers=auth["planner"]).json()
    assert len(page) == 5 and page[0]["task_id"] != first[0]["task_id"]
    assert client.get("/api/tasks?limit=5000", headers=auth["planner"]).status_code in (400, 422)
    for path in ("traffic", "blocks", "resources"):
        assert len(client.get(f"/api/{path}?limit=10", headers=auth["planner"]).json()) == 10


def test_filters_reject_unknown_section(client, auth):
    assert client.get("/api/tasks?section_id=NOPE", headers=auth["planner"]).status_code == 404


def test_urgent_list_for_department_user_is_limited_to_their_department(client, auth):
    body = client.get("/api/tasks/urgent?limit=20", headers=auth["eng"]).json()
    assert body["total"] > 0 and all(i["department"] == "Engineering" for i in body["items"])
    spoof = client.get("/api/tasks/urgent?limit=20&department=TRD", headers=auth["eng"]).json()
    assert all(i["department"] == "Engineering" for i in spoof["items"])


def test_urgent_list_is_sorted_most_urgent_first(client, auth):
    items = client.get("/api/tasks/urgent?limit=100", headers=auth["planner"]).json()["items"]
    rank = {"Critical": 2, "High": 1}
    keys = [(rank[i["severity"]], i["overdue_hours"] or 0, i["risk_score"] or 0) for i in items]
    assert keys == sorted(keys, reverse=True)
    assert all("shortages" in i and "ready_to_start" in i for i in items)


def test_urgent_list_paging_and_errors(client, auth):
    items = client.get("/api/tasks/urgent?limit=10", headers=auth["planner"]).json()["items"]
    page2 = client.get("/api/tasks/urgent?limit=5&skip=5", headers=auth["planner"]).json()["items"]
    assert page2[0]["task_id"] == items[5]["task_id"]
    assert client.get("/api/tasks/urgent", headers=auth["nodept"]).status_code == 403
    assert client.get("/api/tasks/urgent?section_id=NOPE", headers=auth["planner"]).status_code == 404


def test_completed_task_leaves_the_urgent_list(client, auth):
    top = client.get("/api/tasks/urgent?limit=1", headers=auth["planner"]).json()["items"][0]["task_id"]
    assert client.patch(f"/api/tasks/{top}/status", json={"status": "Completed"}, headers=auth["admin"]).status_code == 200
    now_top = client.get("/api/tasks/urgent?limit=1", headers=auth["planner"]).json()["items"][0]["task_id"]
    assert now_top != top
    client.patch(f"/api/tasks/{top}/status", json={"status": "Pending"}, headers=auth["admin"])


def test_dashboard_and_reports_still_work(client, auth):
    assert client.get("/api/dashboard", headers=auth["planner"]).status_code == 200
    r = client.get("/api/reports/weekly?start_date=2025-01-01T00:00:00&end_date=2026-12-31T00:00:00", headers=auth["planner"])
    assert r.status_code == 200
