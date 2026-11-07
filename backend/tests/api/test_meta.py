import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, select

from app.config import Settings
from app.db import Base
from app.models import Category
from app.models.category import SYSTEM_CATEGORIES, system_category_id
from tests.conftest import alembic_config


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_error_envelope_for_unknown_route_and_validation(client, alice):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": "Not Found"}}
    r = alice.post("/expenses", json={"amount_paise": "lots"})
    body = r.json()["error"]
    assert body["code"] == "validation_error"
    assert {tuple(f["loc"]) for f in body["fields"]} >= {
        ("body", "amount_paise"),
        ("body", "category_id"),
    }


def test_openapi_schema_builds(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/expenses" in paths
    assert "/api/v1/cycles/current" in paths


def test_migration_matches_models(db_url):
    engine = create_engine(db_url)
    with engine.connect() as conn:
        diff = compare_metadata(
            MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata
        )
    engine.dispose()
    assert diff == [], diff


def test_system_categories_seeded_with_stable_ids(app):
    with app.state.session_factory() as db:
        rows = db.scalars(select(Category).where(Category.user_id.is_(None))).all()
    assert {(c.id, c.name, c.icon) for c in rows} == {
        (system_category_id(name), name, icon) for name, icon in SYSTEM_CATEGORIES
    }


def test_downgrade_and_upgrade_again(databases):
    cfg = alembic_config(databases.new())
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.mark.parametrize(
    ("given", "used"),
    [
        (
            "postgres://u:p@host/db?sslmode=require",
            "postgresql+psycopg://u:p@host/db?sslmode=require",
        ),
        ("postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg://u@host/db", "postgresql+psycopg://u@host/db"),
        ("sqlite:///./spendahead.db", "sqlite:///./spendahead.db"),
    ],
)
def test_hosted_postgres_urls_get_the_psycopg_driver(given, used):
    assert Settings(_env_file=None, database_url=given).database_url == used
