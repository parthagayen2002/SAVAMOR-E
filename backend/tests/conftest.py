import os
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url
from sqlalchemy.pool import NullPool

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
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))  # configparser escaping
    cfg.attributes["configure_logger"] = False
    return cfg


# Set to run the whole suite on PostgreSQL instead of SQLite, e.g.
#   SPENDAHEAD_TEST_POSTGRES_URL=postgresql+psycopg://postgres@localhost/postgres
# (an admin connection: each test gets its own database, copied from a migrated template).
POSTGRES_URL = os.environ.get("SPENDAHEAD_TEST_POSTGRES_URL")


class Databases:
    """Creates throwaway databases on the backend under test: SQLite files or Postgres DBs."""

    def __init__(self, tmp_path_factory):
        self.tmp = tmp_path_factory
        self.admin = (
            create_engine(POSTGRES_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
            if POSTGRES_URL
            else None
        )
        self.created: list[str] = []

    def _pg(self, sql: str) -> None:
        with self.admin.connect() as conn:
            conn.exec_driver_sql(sql)

    def new(self, template: str | None = None) -> str:
        """An empty database, or a copy of `template` (a URL from this class)."""
        if self.admin is None:
            path = self.tmp.mktemp("db") / "test.db"
            if template:
                shutil.copy(make_url(template).database, path)
            return f"sqlite:///{path}"
        name = f"sa_test_{uuid.uuid4().hex[:12]}"
        source = f" TEMPLATE {make_url(template).database}" if template else ""
        self._pg(f"CREATE DATABASE {name}{source}")
        self.created.append(name)
        return make_url(POSTGRES_URL).set(database=name).render_as_string(hide_password=False)

    def drop(self, url: str) -> None:
        if self.admin is not None:
            name = make_url(url).database
            self._pg(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            self.created.remove(name)

    def close(self) -> None:
        if self.admin is not None:
            for name in list(self.created):
                self._pg(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            self.admin.dispose()


@pytest.fixture(scope="session")
def databases(tmp_path_factory):
    dbs = Databases(tmp_path_factory)
    yield dbs
    dbs.close()


@pytest.fixture(scope="session")
def template_db(databases) -> str:
    """Built once per session by the real migration; each test gets a fresh copy."""
    url = databases.new()
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture
def db_url(databases, template_db):
    url = databases.new(template=template_db)
    yield url
    databases.drop(url)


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
