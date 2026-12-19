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
