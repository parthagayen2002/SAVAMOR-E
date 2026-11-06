import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.clock import FrozenClock
from app.config import Settings
from app.main import API_PREFIX, create_app
from app.models.category import system_category_id

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Wednesday 4 Nov 2026, 12:00 IST. Calendar cycle = 1–30 Nov, 27 days left including today.
FROZEN_AT = datetime(2026, 11, 4, 6, 30, tzinfo=UTC)

FOOD = str(system_category_id("Food"))
TRANSPORT = str(system_category_id("Transport"))
SHOPPING = str(system_category_id("Shopping"))
BILLS = str(system_category_id("Bills & subscriptions"))
ENTERTAINMENT = str(system_category_id("Entertainment"))
OTHER = str(system_category_id("Other"))


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def template_db(tmp_path_factory) -> Path:
    """Built once per session by the real migration; each test gets a fresh copy."""
    path = tmp_path_factory.mktemp("template") / "template.db"
    command.upgrade(alembic_config(f"sqlite:///{path}"), "head")
    return path


@pytest.fixture
def db_url(template_db, tmp_path) -> str:
    path = tmp_path / "test.db"
    shutil.copy(template_db, path)
    return f"sqlite:///{path}"


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_AT)


@pytest.fixture
def app(db_url, clock):
    settings = Settings(
        _env_file=None,
        environment="test",
        database_url=db_url,
        bcrypt_rounds=4,
        jwt_secret="test-secret-" + "x" * 40,
    )
    application = create_app(settings, clock)
    yield application
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


class Api:
    """Thin wrapper: prefixes /api/v1 and sends the bearer token."""

    def __init__(self, client: TestClient, token: str | None = None):
        self.client = client
        self.token = token
        self.user: dict | None = None
        self.refresh_token: str | None = None
        self.password: str | None = None

    def _headers(self, extra=None):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        return headers | (extra or {})

    def request(self, method: str, path: str, **kwargs):
        kwargs["headers"] = self._headers(kwargs.get("headers"))
        return self.client.request(method, API_PREFIX + path, **kwargs)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)

    def relogin(self) -> None:
        """Fresh tokens; needed after moving the frozen clock forward past token expiry."""
        body = self.ok(
            "POST", "/auth/login", json={"email": self.user["email"], "password": self.password}
        )
        self.token, self.refresh_token = body["access_token"], body["refresh_token"]

    def ok(self, method: str, path: str, status: int = 200, **kw):
        response = self.request(method, path, **kw)
        assert response.status_code == status, response.text
        return response.json() if response.content else None


def register(client: TestClient, email: str, password: str = "correct horse 1") -> Api:
    api = Api(client)
    response = api.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    body = response.json()
    api.token = body["access_token"]
    api.refresh_token = body["refresh_token"]
    api.user = body["user"]
    api.password = password
    return api


@pytest.fixture
def alice(client) -> Api:
    return register(client, "alice@example.com")


@pytest.fixture
def bob(client) -> Api:
    return register(client, "bob@example.com")


def error_code(response) -> str:
    return response.json()["error"]["code"]
