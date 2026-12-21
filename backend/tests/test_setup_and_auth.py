from tests.conftest import PASSWORD


def test_health_check(client):
    r = client.get("/api/health")
    assert r.status_code == 200


def test_cors_allows_the_configured_frontend(client):
    r = client.options("/api/sections", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_rejects_other_origins(client):
    r = client.options("/api/sections", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") is None


def test_sections_route_is_not_doubled(client, auth):
    assert client.get("/api/sections", headers=auth["viewer"]).status_code == 200
    assert client.get("/api/api/sections", headers=auth["viewer"]).status_code == 404


def test_login_success_and_failure(client):
    ok = client.post("/api/auth/login", data={"username": "admin", "password": PASSWORD})
    assert ok.status_code == 200 and ok.json()["access_token"]
    assert client.post("/api/auth/login", data={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "nobody", "password": PASSWORD}).status_code == 401


def test_passwords_are_stored_hashed(mongo, run_async):
    async def fetch():
        return await mongo.users.find_one({"username": "admin"})
    user = run_async(fetch())
    assert user["hashed_password"] != PASSWORD
    assert user["hashed_password"].startswith("$2")  # bcrypt


def test_protected_routes_need_a_token(client):
    for path in ("/api/sections", "/api/tasks", "/api/tasks/urgent", "/api/alerts", "/api/dashboard",
                 "/api/health-map", "/api/plans", "/api/auth/me"):
        assert client.get(path).status_code == 401, path


def test_me_returns_role_and_department_without_password(client, auth):
    r = client.get("/api/auth/me", headers=auth["eng"])
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "Engineering/S&T/TRD" and body["department"] == "Engineering"
    assert "hashed_password" not in body and "password" not in body


def test_only_admin_can_register_users(client, auth):
    new = {"username": "newuser", "password": "Pass12345", "role": "Viewer"}
    assert client.post("/api/auth/register", json=new, headers=auth["planner"]).status_code == 403
    assert client.post("/api/auth/register", json=new, headers=auth["viewer"]).status_code == 403


def test_guest_disabled_by_default(client, monkeypatch):
    monkeypatch.delenv("GUEST_ACCESS_ENABLED", raising=False)
    r = client.post("/api/auth/guest")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"


def test_guest_login_reads_and_blocks_writes(client, monkeypatch):
    monkeypatch.setenv("GUEST_ACCESS_ENABLED", "true")
    r = client.post("/api/auth/guest")
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "Viewer"
    assert body["access_token"]
    headers = {"Authorization": f"Bearer {body['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    me_body = me.json()
    assert me_body["role"] == "Viewer"
    assert me_body["full_name"] == "Guest viewer"
    assert me_body["username"] == "guest_viewer"

    # Guest can read
    for path in ("/api/dashboard", "/api/tasks/urgent", "/api/plans", "/api/alerts"):
        assert client.get(path, headers=headers).status_code == 200, path

    # Guest cannot write anywhere
    assert client.post("/api/optimize", json={}, headers=headers).status_code == 403
    assert client.post("/api/replan", json={}, headers=headers).status_code == 403
    assert client.patch("/api/tasks/T-1/status", json={"status": "Completed"}, headers=headers).status_code == 403
    assert client.post("/api/alerts/refresh", headers=headers).status_code == 403
    assert client.post("/api/alerts/ALT-1/acknowledge", headers=headers).status_code == 403
    assert client.post("/api/auth/register", json={"username": "x", "password": "Password1", "role": "Viewer"}, headers=headers).status_code == 403

    # /auth/login cannot be used with the guest username
    assert client.post("/api/auth/login", data={"username": "guest_viewer", "password": ""}).status_code in (400, 401)
    assert client.post("/api/auth/login", data={"username": "guest_viewer", "password": PASSWORD}).status_code == 401
