from fastapi import APIRouter

from app.api.deps import DB, CurrentUser, Now
from app.schemas.forecast import ForecastOut, LeaderboardOut
from app.services import forecasting

router = APIRouter(tags=["forecast"])


@router.get("/forecast/current", response_model=ForecastOut)
def forecast(user: CurrentUser, db: DB, now: Now):
    """Projected total for the current cycle. The model is chosen by the backtest; `meta.label`
    and `meta.allowed_badges` say what the app may claim about it."""
    return forecasting.forecast(db, user, now)


@router.get("/forecast/leaderboard", response_model=LeaderboardOut)
def leaderboard(user: CurrentUser, db: DB, now: Now):
    """Rolling-origin backtest of every candidate model on this user's own history. Cached
    until the history changes (normally once a day)."""
    return forecasting.leaderboard(db, user, now)
