"""Developer CLI.

    uv run python -m app.cli seed-demo --email demo@example.com --password demo-pass-1 \\
        --profile young_professional --months 4 --seed 42
    uv run python -m app.cli wipe-demo --email demo@example.com
    uv run python -m app.cli evaluate-forecasts --users 50 --days 120 --seed 1000
"""

import argparse
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.clock import SystemClock
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.domain.synthetic.profiles import PROFILES
from app.errors import ApiError
from app.models import User
from app.schemas.auth import RegisterIn
from app.services import auth as auth_service
from app.services import demo


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed-demo", help="create (if needed) and fill a demo account")
    seed.add_argument("--email", required=True)
    seed.add_argument("--password", help="required only when the account doesn't exist yet")
    seed.add_argument("--profile", choices=sorted(PROFILES), default="young_professional")
    seed.add_argument("--months", type=int, choices=range(3, 7), default=4, metavar="3..6")
    seed.add_argument("--seed", type=int, default=42)

    wipe = sub.add_parser("wipe-demo", help="delete all synthetic data of an account")
    wipe.add_argument("--email", required=True)

    ev = sub.add_parser(
        "evaluate-forecasts", help="backtest every model on synthetic users (no database)"
    )
    ev.add_argument("--users", type=int, default=50, help="users per profile")
    ev.add_argument("--days", type=int, default=120, help="days of history per user (≥ 60)")
    ev.add_argument("--seed", type=int, default=1000, help="seed of the first user")
    ev.add_argument("--now", default="2026-11-04T06:30:00+00:00", help="fixed 'now' (ISO)")
    ev.add_argument("--out", help="write markdown here instead of stdout")

    an = sub.add_parser(
        "evaluate-anomalies",
        help="MAD vs IsolationForest on synthetic users with planted anomalies (needs dev deps)",
    )
    an.add_argument("--users", type=int, default=50, help="users per profile")
    an.add_argument("--days", type=int, default=120, help="days of history per user")
    an.add_argument("--seed", type=int, default=2000, help="seed of the first user")
    an.add_argument("--now", default="2026-11-04T06:30:00+00:00", help="fixed 'now' (ISO)")
    an.add_argument("--out", help="write markdown here instead of stdout")

    sub.add_parser(
        "send-morning-push",
        help="send the generic morning push to phones due this hour (run hourly)",
    )
    return parser


def _send_morning_push(settings: Settings, client=None) -> int:
    import httpx

    from app.services import push

    engine = make_engine(settings.database_url)
    try:
        with make_session_factory(engine)() as db, client or httpx.Client() as http:
            result = push.send_morning(db, SystemClock().now(), http)
        print("Morning push:", asdict(result))
    finally:
        engine.dispose()
    return 0


def _evaluate(args) -> int:
    if args.command == "evaluate-anomalies":
        from app.domain.anomaly_evaluation import evaluate, to_markdown
    else:
        from app.domain.forecast.evaluation import evaluate, to_markdown

    now = datetime.fromisoformat(args.now).astimezone(UTC)
    results = evaluate(
        sorted(PROFILES), args.users, args.days, args.seed, now, ZoneInfo("Asia/Kolkata")
    )
    text = to_markdown(results, args.users, args.days, args.seed)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"Wrote {args.out}")
    else:
        print(text)
    return 0


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command in ("evaluate-forecasts", "evaluate-anomalies"):
        return _evaluate(args)
    settings = settings or Settings()
    if args.command == "send-morning-push":
        return _send_morning_push(settings)
    engine = make_engine(settings.database_url)
    now = SystemClock().now()
    try:
        with make_session_factory(engine)() as db:
            email = args.email.strip().lower()
            user = db.scalar(select(User).where(User.email == email))
            if args.command == "seed-demo":
                if user is None:
                    if not args.password:
                        print(f"No account {email}; pass --password to create it.", file=sys.stderr)
                        return 2
                    user, _, key = auth_service.register(
                        db, RegisterIn(email=email, password=args.password), settings, now
                    )
                    print(f"Created account {email}")
                    print(f"Recovery key: {key} (save it; it isn't shown again)")
                result = demo.seed(db, user, args.profile, args.months, args.seed, now)
                print("Seeded synthetic data:", asdict(result))
            else:
                if user is None:
                    print(f"No account {email}", file=sys.stderr)
                    return 2
                print("Deleted synthetic rows:", asdict(demo.wipe(db, user)))
    except ApiError as exc:
        print(f"Error ({exc.code}): {exc.message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
