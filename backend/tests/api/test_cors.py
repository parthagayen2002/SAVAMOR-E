import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def preflight(client, origin):
    return client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "http://192.168.1.28:8081",
        "http://10.0.0.5:19006",
    ],
)
def test_expo_web_dev_server_may_call_the_api(client, origin):
    r = preflight(client, origin)
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in r.headers  # bearer tokens, no cookies
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "x@example.com", "password": "nope-nope-1"},
        headers={"Origin": origin},
    )
    assert login.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example",
        "http://localhost:3000",
        "http://192.168.1.28:8081.evil.example",
        "https://localhost:8081",
    ],
)
def test_other_sites_are_refused(client, origin):
    r = preflight(client, origin)
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


def prod_client(db_url, **extra):
    settings = Settings(
        _env_file=None, environment="prod", database_url=db_url, jwt_secret="p" * 40, **extra
    )
    return TestClient(create_app(settings))


def test_production_allows_only_configured_origins(db_url):
    with prod_client(db_url) as c:
        assert "access-control-allow-origin" not in preflight(c, "http://localhost:8081").headers
    with prod_client(db_url, cors_origins=["https://spendahead.example"]) as c:
        ok = preflight(c, "https://spendahead.example")
        assert ok.headers["access-control-allow-origin"] == "https://spendahead.example"
        assert "access-control-allow-origin" not in preflight(c, "http://localhost:8081").headers


def test_phone_requests_without_origin_are_unaffected(client):
    r = client.get("/health")
    assert r.status_code == 200 and "access-control-allow-origin" not in r.headers


WEB_APP = "https://parthagayen2002.github.io"


def test_production_allows_the_home_screen_web_app_without_any_setting(db_url):
    with prod_client(db_url) as c:
        ok = preflight(c, WEB_APP)
        assert ok.status_code == 200
        assert ok.headers["access-control-allow-origin"] == WEB_APP
        assert "access-control-allow-origin" not in preflight(c, "https://evil.example").headers


def test_the_web_app_stays_allowed_next_to_configured_origins(db_url):
    with prod_client(db_url, cors_origins=["https://spendahead.example"]) as c:
        assert preflight(c, WEB_APP).headers["access-control-allow-origin"] == WEB_APP
        other = preflight(c, "https://spendahead.example")
        assert other.headers["access-control-allow-origin"] == "https://spendahead.example"


@pytest.mark.parametrize(
    "typed",
    [
        '["https://spendahead.example"]',
        '["https://spendahead.example/"]',
        "https://spendahead.example",
        "https://spendahead.example/",
        "https://spendahead.example/SAVAMOR-E",
        "[https://spendahead.example]",
        ' "https://spendahead.example" ',
        "https://other.example, https://SpendAhead.example/",
    ],
)
def test_cors_origins_setting_is_read_however_it_was_typed(monkeypatch, typed):
    """A Render value typed a little wrong must neither stop the server starting nor miss."""
    monkeypatch.setenv("SPENDAHEAD_CORS_ORIGINS", typed)
    settings = Settings(_env_file=None)
    assert "https://spendahead.example" in settings.allowed_origins()
    assert WEB_APP in settings.allowed_origins()


def test_an_empty_cors_origins_setting_is_fine(monkeypatch):
    monkeypatch.setenv("SPENDAHEAD_CORS_ORIGINS", "")
    assert Settings(_env_file=None).allowed_origins() == [WEB_APP]
