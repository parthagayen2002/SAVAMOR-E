# Savamore API

FastAPI + SQLAlchemy 2 + Alembic. It uses SQLite in development, and the migrations are ready for PostgreSQL.

- All money is stored as **integer paise** (₹1 = 100 paise).
- All dates are grouped by days in the user's timezone (India Standard Time by default).

## One-time setup (macOS)

```bash
# 1. Put uv on your PATH. uv was installed with `pip3 install --user uv`.
#    Add this line to ~/.zshrc, then open a new terminal:
export PATH="$HOME/Library/Python/3.9/bin:$PATH"
uv --version                      # should print a version

# 2. Install Python 3.12 and the dependencies into backend/.venv
cd ~/Desktop/spendure/backend
uv sync

# 3. Create your local config and a real secret
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
#    → paste the output as SPENDAHEAD_JWT_SECRET in .env (never commit .env)

# 4. Create the database (spendahead.db) with the built-in categories
uv run alembic upgrade head
```

## Run the API

```bash
cd ~/Desktop/spendure/backend

# On this Mac only:
uv run uvicorn app.main:create_app --factory --reload

# Reachable from your phone on the same Wi-Fi (for Expo Go):
uv run uvicorn app.main:create_app --factory --reload --host 0.0.0.0 --port 8000
ipconfig getifaddr en0            # your Mac's LAN IP, e.g. 192.168.1.20
#    → the app's EXPO_PUBLIC_API_URL becomes http://192.168.1.20:8000
#    macOS may ask to allow incoming connections for Python: choose Allow.
```

- Interactive API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Demo (synthetic) data

The CLI creates the account if it doesn't exist, then fills it with 3–6 months of realistic, clearly labelled synthetic data:

```bash
uv run python -m app.cli seed-demo --email demo@example.com --password demo-pass-1 \
    --profile young_professional --months 4 --seed 42
uv run python -m app.cli wipe-demo --email demo@example.com
```

The profiles are `student` and `young_professional`. The same seed always produces the same data. Synthetic data can only be loaded into an account that has no real data.

The app uses the same features through the API: `POST /api/v1/demo/seed` loads demo data, and `DELETE /api/v1/demo/data` wipes it. Every generated row has `is_synthetic: true`, and the app shows a "Demo data" badge.

## Forecasting (Phase 3)

- `GET /api/v1/forecast/current`: this cycle's projected total. `meta.label` and `meta.allowed_badges` say what the app may claim at the user's data tier.
- `GET /api/v1/forecast/leaderboard`: a rolling-origin backtest of every candidate model on the user's own history. The first call after the history changes takes about 2 s (6 months of data). After that, it's served from the `backtest_runs` cache in milliseconds.

Reproduce the offline evaluation in `docs/EVALUATION.md`. It needs no database and takes about 2 minutes:

```bash
uv run python -m app.cli evaluate-forecasts --users 50 --days 120 --seed 1000
```

## Tests and lint

```bash
uv run pytest                     # each test runs on a fresh copy of a migrated database
uv run pytest --cov=app           # with a coverage report
uv run ruff check . && uv run ruff format --check .
```

**On PostgreSQL** (what production uses). Point the suite at any Postgres you can create databases on;
each test gets its own database, copied from one migrated template, and all are dropped afterwards:

```bash
# No Docker needed: pgserver bundles PostgreSQL 16 and prints a connection URI
uv run --with pgserver python -c "import pgserver; print(pgserver.get_server('/tmp/sa-pg', cleanup_mode=None).get_uri())"
#   → postgresql://postgres:@/postgres?host=/…/python_PostgresServer/…
SPENDAHEAD_TEST_POSTGRES_URL="postgresql+psycopg://postgres@/postgres?host=/…/python_PostgresServer/…" uv run pytest
```

GitHub Actions (`.github/workflows/ci.yml`) runs the suite on SQLite **and** PostgreSQL 16 on every push,
plus the app's typecheck, lint and tests.

## Database migrations

```bash
uv run alembic revision --autogenerate -m "describe change"   # after editing app/models
uv run alembic upgrade head
```

## Conventions

- **Errors** always have the shape `{"error": {"code", "message", "fields"?, "data"?}}`.
- **Tokens:**
  - The access token lasts 15 minutes. The refresh token rotates on every use.
  - Both are returned in the JSON body.
  - Reusing an old refresh token signs out every session, so the app must only refresh once at a time.
- **Time:** all time-dependent logic reads `app.state.clock`. Tests freeze it at 2026-11-04 12:00 IST.
- **`app/domain/` is pure:** no database and no clock. It holds the cycle maths, recurrences, money formatting, the ledger and the synthetic generator.
