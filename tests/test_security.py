"""Tests du TP « API & Sécurité » : une section par étape."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import JWT_ALGORITHM, JWT_ISSUER, SECRET_KEY
from app.main import app
from app.rate_limit import limiter


# --------------------------------------------------------------------------
# 1. En-têtes HTTP (Helmet) et CORS
# --------------------------------------------------------------------------
def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["strict-transport-security"].startswith("max-age=")
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-store"


def test_security_headers_on_errors(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["x-content-type-options"] == "nosniff"


def test_docs_page_can_load_swagger(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "cdn.jsdelivr.net" in r.headers["content-security-policy"]


def test_cors_allowed_origin(client):
    r = client.options("/api/v1/users", headers={
        "Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_unknown_origin_refused(client):
    r = client.options("/api/v1/users", headers={
        "Origin": "https://site-malveillant.example", "Access-Control-Request-Method": "GET"})
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers
    r = client.get("/api/health", headers={"Origin": "https://site-malveillant.example"})
    assert "access-control-allow-origin" not in r.headers


# --------------------------------------------------------------------------
# 2. JWT
# --------------------------------------------------------------------------
def _token(**overrides) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": "1", "iss": JWT_ISSUER, "iat": now, "exp": now + timedelta(minutes=5)}
    payload.update(overrides)
    key = payload.pop("_key", SECRET_KEY)
    return jwt.encode({k: v for k, v in payload.items() if v is not None}, key, algorithm=JWT_ALGORITHM)


def test_login_returns_jwt(api):
    api.user("alice")
    payload = jwt.decode(api.tokens["alice"], SECRET_KEY, algorithms=[JWT_ALGORITHM], issuer=JWT_ISSUER)
    assert payload["sub"] == str(api.ids["alice"]) and "exp" in payload


@pytest.mark.parametrize("token, message", [
    (None, "Jeton manquant"),
    ("pas-un-jeton", "Jeton invalide"),
    ("expired", "Jeton expiré"),
    ("wrong-key", "Jeton invalide"),
    ("wrong-issuer", "Jeton invalide"),
    ("alg-none", "Jeton invalide"),
    ("no-exp", "Jeton invalide"),
])
def test_bad_tokens_rejected(api, token, message):
    api.user("alice")
    tokens = {
        "expired": _token(exp=datetime.now(timezone.utc) - timedelta(minutes=1)),
        "wrong-key": _token(_key="une-autre-cle-secrete-de-32-caracteres-min"),
        "wrong-issuer": _token(iss="pirate"),
        "alg-none": jwt.encode({"sub": "1", "iss": JWT_ISSUER}, None, algorithm="none"),
        "no-exp": _token(exp=None),
    }
    token = tokens.get(token, token)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r = api.client.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 401
    assert r.json()["detail"].startswith(message)
    assert r.headers["www-authenticate"] == "Bearer"


def test_token_of_deleted_user_rejected(api):
    uid = api.user("alice")
    assert api.delete(f"/users/{uid}", "alice").status_code == 204
    assert api.get("/auth/me", "alice").status_code == 401


# --------------------------------------------------------------------------
# 3. Validation des entrées
# --------------------------------------------------------------------------
def test_validation_details_every_field(client):
    r = client.post("/api/v1/users", json={
        "username": "<script>", "email": "pas-un-email", "password": "sanschiffre", "is_admin": True})
    assert r.status_code == 422
    body = r.json()
    fields = {e["field"] for e in body["errors"]}
    assert fields == {"username", "email", "password", "is_admin"}
    # La valeur envoyée (ici le mot de passe) n'est jamais renvoyée
    assert "sanschiffre" not in r.text


@pytest.mark.parametrize("password", ["court1", "seulementdeslettres", "12345678", "a1" * 65])
def test_weak_passwords_rejected(client, password):
    r = client.post("/api/v1/users", json={"username": "bob", "email": "bob@example.com", "password": password})
    assert r.status_code == 422


def test_inputs_are_trimmed_and_html_refused(api):
    api.user("alice")
    r = api.post("/groups", "alice", json={"name": "  Randonneurs  "})
    assert r.status_code == 201 and r.json()["name"] == "Randonneurs"
    assert api.post("/groups", "alice", json={"name": "<img src=x onerror=alert(1)>"}).status_code == 422
    assert api.post("/groups", "alice", json={"name": "Ok", "icon_url": "javascript:alert(1)"}).status_code == 422


def test_body_too_large(api):
    api.user("alice")
    r = api.client.post("/api/v1/groups", content=b"x" * (2 * 1024 * 1024),
                        headers={**api.headers("alice"), "Content-Type": "application/json"})
    assert r.status_code == 413


# --------------------------------------------------------------------------
# 4. Rate limiting
# --------------------------------------------------------------------------
@pytest.fixture()
def rate_limited():
    limiter.reset()
    limiter.enabled = True
    yield limiter
    limiter.enabled = False
    limiter.reset()


def test_login_brute_force_blocked(api, rate_limited):
    api.user("alice")  # 1 connexion
    codes = [api.post("/auth/login", json={"email": "alice@example.com", "password": "mauvais123"}).status_code
             for _ in range(5)]
    assert codes == [401, 401, 401, 401, 429]
    r = api.post("/auth/login", json={"email": "alice@example.com", "password": "motdepasse1"})
    assert r.status_code == 429  # même le bon mot de passe attend la fin de la fenêtre
    assert "retry-after" in r.headers
    assert r.headers["x-content-type-options"] == "nosniff"


def test_global_limit_100_per_hour_per_user(api, rate_limited):
    api.user("alice")
    api.user("bob")
    # 2 requêtes déjà faites par alice (création du compte + connexion), comptées par IP ;
    # avec son jeton, alice a 100 requêtes, toutes routes confondues
    for i in range(100):
        assert api.get("/auth/me" if i % 2 else f"/users/{api.ids['alice']}", "alice").status_code == 200
    r = api.get("/auth/me", "alice")
    assert r.status_code == 429
    assert r.headers["x-ratelimit-limit"] == "100" and "retry-after" in r.headers
    # Bob a son propre compteur
    assert api.get("/auth/me", "bob").status_code == 200


# --------------------------------------------------------------------------
# 6. Gestion des erreurs
# --------------------------------------------------------------------------
def test_internal_error_hides_details():
    @app.get("/api/_test_crash", include_in_schema=False)
    def crash():
        raise RuntimeError("SELECT * FROM users WHERE password_hash = 'secret'")

    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/api/_test_crash")
        assert r.status_code == 500
        assert r.json()["detail"] == "Erreur interne du serveur."
        assert "error_id" in r.json()
        assert "SELECT" not in r.text and "Traceback" not in r.text
    finally:
        app.router.routes = [route for route in app.router.routes if getattr(route, "path", "") != "/api/_test_crash"]


def test_unknown_route_is_clean_404(client):
    r = client.get("/api/v1/nexiste-pas")
    assert r.status_code == 404
    assert r.json() == {"detail": "Ressource introuvable."}
