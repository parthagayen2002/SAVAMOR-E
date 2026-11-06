import uuid
from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import OutModel
from app.schemas.expense import ExpenseOut


class InsightCategory(OutModel):
    id: uuid.UUID
    name: str


class CounterfactualOut(OutModel):
    text: str = Field(description="A what-if computed from the same facts")
    facts: dict[str, str]


class InsightOut(OutModel):
    id: str = Field(description="Stable for the same finding, so a dismissal sticks")
    type: Literal["anomaly", "trend", "category_overrun"]
    severity: Literal["alert", "warn", "good"]
    title: str
    body: str
    body_source: Literal["template", "ai"] = Field(
        default="template",
        description="ai: reworded by the AI and every number checked against `facts`",
    )
    facts: dict[str, str] = Field(
        description="The only numbers the title and body may mention, already formatted"
    )
    category: InsightCategory | None
    counterfactual: CounterfactualOut | None
    sources_label: str = Field(description="What the source list is, e.g. 'Food this cycle'")
    sources: list[ExpenseOut] = Field(description="Why? The expenses behind it, biggest first")
    sources_total: int = Field(description="All matching expenses (the list is capped at 30)")
    dismissed: bool


class InsightsOut(OutModel):
    cycle_start: date
    cycle_end: date
    today: date
    insights: list[InsightOut]
    dismissed_count: int
    method: str = (
        "Found by comparing with your own history: unusual = far outside your normal range for "
        "that shop or category and at least 3× the usual amount; trends compare with the same "
        "day of last cycle."
    )
