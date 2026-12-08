def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_signup_login_me(api):
    uid = api.user("alice")
    r = api.get("/auth/me", "alice")
    assert r.status_code == 200
    assert r.json()["id"] == uid
    assert "password_hash" not in r.json()


def test_email_unique(api):
    api.user("alice")
    r = api.post("/users", json={"username": "other", "email": "ALICE@example.com", "password": "motdepasse1"})
    assert r.status_code == 409


def test_invalid_email_and_short_password(api):
    assert api.post("/users", json={"username": "bob", "email": "pas-un-email", "password": "motdepasse1"}).status_code == 422
    assert api.post("/users", json={"username": "bob", "email": "b@example.com", "password": "court"}).status_code == 422


def test_login_wrong_password(api):
    api.user("alice")
    r = api.post("/auth/login", json={"email": "alice@example.com", "password": "mauvais!!"})
    assert r.status_code == 401


def test_auth_required(api):
    assert api.get("/users").status_code == 401
    r = api.client.get("/api/v1/users", headers={"Authorization": "Bearer faux"})
    assert r.status_code == 401


def test_password_is_salted(api):
    from app.security import hash_password, verify_password

    h1, h2 = hash_password("secret123"), hash_password("secret123")
    assert h1 != h2
    assert verify_password("secret123", h1) and not verify_password("autre", h1)


def test_search_update_delete(api):
    alice = api.user("alice")
    bob = api.user("bob")
    r = api.get("/users", "alice", params={"q": "bo"})
    assert [u["id"] for u in r.json()] == [bob]

    assert api.put(f"/users/{bob}", "alice", json={"bio": "x"}).status_code == 403
    r = api.put(f"/users/{alice}", "alice", json={"bio": "Hello", "email": "bob@example.com"})
    assert r.status_code == 409
    r = api.put(f"/users/{alice}", "alice", json={"bio": "Hello"})
    assert r.json()["bio"] == "Hello"

    assert api.delete(f"/users/{bob}", "alice").status_code == 403
    assert api.delete(f"/users/{alice}", "alice").status_code == 204
    assert api.get(f"/users/{alice}", "bob").status_code == 404


def test_pagination(api):
    api.user("alice")
    for i in range(5):
        r = api.post("/users", json={"username": f"user{i}", "email": f"u{i}@example.com", "password": "motdepasse1"})
        assert r.status_code == 201
    r = api.get("/users", "alice", params={"skip": 2, "limit": 2})
    assert len(r.json()) == 2
