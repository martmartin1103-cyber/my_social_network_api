import os
import tempfile

# Base de test isolée, avant tout import de l'application
_tmp_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp_dir, 'test.db')}"
# Les tests enchaînent des centaines de requêtes : limite désactivée (testée à part)
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


class Api:
    """Petit utilitaire : crée des utilisateurs et appelle l'API en leur nom."""

    def __init__(self, client: TestClient):
        self.client = client
        self.tokens: dict[str, str] = {}
        self.ids: dict[str, int] = {}

    def user(self, name: str) -> int:
        r = self.client.post(
            "/api/v1/users",
            json={"username": name, "email": f"{name}@example.com", "password": "motdepasse1", "first_name": name},
        )
        assert r.status_code == 201, r.text
        self.ids[name] = r.json()["id"]
        r = self.client.post("/api/v1/auth/login", json={"email": f"{name}@example.com", "password": "motdepasse1"})
        assert r.status_code == 200, r.text
        self.tokens[name] = r.json()["access_token"]
        return self.ids[name]

    def headers(self, name: str | None) -> dict:
        return {"Authorization": f"Bearer {self.tokens[name]}"} if name else {}

    def req(self, method: str, url: str, as_: str | None = None, **kwargs):
        return self.client.request(method, f"/api/v1{url}", headers=self.headers(as_), **kwargs)

    def get(self, url, as_=None, **kw):
        return self.req("GET", url, as_, **kw)

    def post(self, url, as_=None, **kw):
        return self.req("POST", url, as_, **kw)

    def put(self, url, as_=None, **kw):
        return self.req("PUT", url, as_, **kw)

    def patch(self, url, as_=None, **kw):
        return self.req("PATCH", url, as_, **kw)

    def delete(self, url, as_=None, **kw):
        return self.req("DELETE", url, as_, **kw)

    # Raccourcis
    def event(self, as_: str, **overrides) -> dict:
        body = {
            "name": "Soirée",
            "start_date": "2027-06-01T19:00:00",
            "end_date": "2027-06-01T23:00:00",
            "location": "Paris",
        }
        body.update(overrides)
        group_id = body.pop("group_id", None)
        url = f"/groups/{group_id}/events" if group_id else "/events"
        r = self.post(url, as_, json=body)
        assert r.status_code == 201, r.text
        return r.json()

    def group(self, as_: str, **overrides) -> dict:
        body = {"name": "Groupe", "group_type": "public"}
        body.update(overrides)
        r = self.post("/groups", as_, json=body)
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture()
def api(client):
    return Api(client)
