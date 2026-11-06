from typing import Literal

from fastapi import APIRouter, Response

from app.api.deps import DB, CurrentUser, Now, Rephraser
from app.schemas.insights import InsightsOut
from app.services import insights

router = APIRouter(tags=["insights"])


@router.get("/insights", response_model=InsightsOut)
def list_insights(
    user: CurrentUser,
    db: DB,
    now: Now,
    rephraser: Rephraser,
    include_dismissed: bool = False,
    wording: Literal["template", "friendly"] = "template",
):
    """Findings about this cycle, most urgent first. Each carries the exact facts it may mention
    and the expenses behind it (`sources`, the "Why?"). `wording=friendly` asks for AI rewording
    (only if the server has it on); any wording that fails the fact check stays the template."""
    use = rephraser if wording == "friendly" else None
    return insights.list_insights(db, user, now, include_dismissed, use)


@router.post("/insights/{insight_id}/dismiss", status_code=204)
def dismiss(insight_id: str, user: CurrentUser, db: DB, now: Now):
    insights.dismiss(db, user, insight_id, now)
    return Response(status_code=204)


@router.delete("/insights/dismissals")
def restore(user: CurrentUser, db: DB) -> dict[str, int]:
    """Show every dismissed insight again."""
    return {"restored": insights.restore_all(db, user)}
