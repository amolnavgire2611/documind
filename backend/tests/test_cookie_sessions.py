# Author: Amol Navgire
def test_browser_cookie_session_is_http_only_and_csrf_protected(client):
    email = "cookie-session@example.com"
    password = "long-password-123"
    assert client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Cookie Session", "password": password},
    ).status_code == 201

    denied_origin = client.post(
        "/api/v1/auth/session/login",
        headers={"Origin": "https://attacker.example"},
        json={"email": email, "password": password},
    )
    assert denied_origin.status_code == 403

    login = client.post("/api/v1/auth/session/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert "access_token" not in login.json()
    assert "refresh_token" not in login.json()
    cookies = "\n".join(login.headers.get_list("set-cookie"))
    assert "documind_access=" in cookies and "HttpOnly" in cookies
    assert "documind_refresh=" in cookies and "HttpOnly" in cookies
    assert "documind_csrf=" in cookies
    assert client.get("/api/v1/auth/me").status_code == 200

    denied = client.patch("/api/v1/auth/me", json={"full_name": "Missing CSRF"})
    assert denied.status_code == 403
    csrf = client.cookies.get("documind_csrf")
    changed = client.patch(
        "/api/v1/auth/me",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Cookie Updated"},
    )
    assert changed.status_code == 200
    assert changed.json()["full_name"] == "Cookie Updated"

    denied_refresh = client.post("/api/v1/auth/session/refresh")
    assert denied_refresh.status_code == 403
    refreshed = client.post(
        "/api/v1/auth/session/refresh", headers={"X-CSRF-Token": csrf}
    )
    assert refreshed.status_code == 204
    assert refreshed.content == b""
    assert client.get("/api/v1/auth/me").status_code == 200

    csrf = client.cookies.get("documind_csrf")
    logout = client.post(
        "/api/v1/auth/session/logout", headers={"X-CSRF-Token": csrf}
    )
    assert logout.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
