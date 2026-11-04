"""Developer CLI.

    uv run python -m app.cli seed-demo --email demo@example.com --password demo-pass-1 \\
        --profile young_professional --months 4 --seed 42
    uv run python -m app.cli wipe-demo --email demo@example.com
"""

import argparse
import sys
from dataclasses import asdict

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
    return parser


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = settings or Settings()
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
                    user, _ = auth_service.register(
                        db, RegisterIn(email=email, password=args.password), settings, now
                    )
                    print(f"Created account {email}")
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
