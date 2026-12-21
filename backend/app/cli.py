"""Developer CLI.

uv run python -m app.cli evaluate-forecasts --users 50 --days 120 --seed 1000
"""

import argparse
from dataclasses import asdict
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.clock import SystemClock
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.domain.synthetic.profiles import PROFILES


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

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
    return _send_morning_push(settings or Settings())


if __name__ == "__main__":
    raise SystemExit(main())
