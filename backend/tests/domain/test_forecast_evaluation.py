from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.cli import main as cli_main
from app.domain.forecast.evaluation import evaluate, to_markdown
from app.domain.forecast.models import MODELS, candidates_for

NOW = datetime(2026, 11, 4, 6, 30, tzinfo=UTC)
TZ = ZoneInfo("Asia/Kolkata")


def test_evaluation_is_deterministic_and_covers_every_model():
    a = evaluate(["student"], users=2, days=75, seed=5, now=NOW, tz=TZ)
    b = evaluate(["student"], users=2, days=75, seed=5, now=NOW, tz=TZ)
    assert to_markdown(a, 2, 75, 5) == to_markdown(b, 2, 75, 5)

    tier1, tier2 = a["student"]
    assert tier1.users == tier2.users == 2
    assert set(tier1.models) == {m.name for m in candidates_for(1)}
    assert set(tier2.models) == set(MODELS)
    assert sum(tier2.selected.values()) == 2
    assert all(len(agg.cum_mae) == 2 for agg in tier2.models.values())
    assert tier2.models["naive_mean_28"].skill == [0.0, 0.0]


def test_cli_prints_markdown(capsys):
    assert cli_main(["evaluate-forecasts", "--users", "1", "--days", "65", "--seed", "3"]) == 0
    out = capsys.readouterr().out
    assert "### student · tier 2" in out and "### young_professional · tier 1" in out
    assert "--users 1 --days 65 --seed 3" in out
