import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import OptionalText, OutModel, Paise

CategorySource = Literal["rule", "guess", "none", "user"]
RowStatus = Literal["ready", "needs_review", "duplicate", "skipped", "imported"]


# ---------- typed shorthand (stateless) ----------


class NaturalIn(BaseModel):
    text: str = Field(min_length=1, max_length=2_000, examples=["chai 20, auto 80 yesterday"])


class DraftOut(OutModel):
    text: str = Field(description="The piece of the input this draft came from")
    amount_paise: int | None
    spent_on: date
    merchant: str | None
    note: str | None
    category_id: uuid.UUID | None
    category_name: str | None
    category_source: CategorySource = Field(
        description="rule: your earlier choice for this shop · guess: from the words · none"
    )
    confidence: float
    problems: list[str]


class NaturalOut(OutModel):
    drafts: list[DraftOut]
    note: str = "Nothing is saved yet: check the drafts, then save them with POST /expenses/bulk."


# ---------- SMS / CSV imports (reviewed, then confirmed) ----------


class SmsImportIn(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=50_000,
        description="One or more bank SMS, separated by a blank line",
    )


class BillImportIn(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=20_000,
        description="The text the phone read from a photo of one bill (the photo is not sent)",
    )


class CsvImportIn(BaseModel):
    filename: OptionalText(200) = None
    content: str = Field(min_length=1, max_length=2_000_000, description="The CSV file's text")


class ImportRowOut(OutModel):
    id: uuid.UUID
    position: int
    raw_text: str
    kind: Literal["debit", "credit", "not_transaction"]
    reason: str | None
    explanation: str | None = Field(description="Why the row is skipped or needs a look")
    amount_paise: int | None
    spent_on: date | None
    merchant: str | None
    account: str | None
    reference: str | None
    category_id: uuid.UUID | None
    category_name: str | None
    category_source: CategorySource
    confidence: float
    status: RowStatus
    duplicate_of_expense_id: uuid.UUID | None
    expense_id: uuid.UUID | None


class ImportBatchOut(OutModel):
    id: uuid.UUID
    source: Literal["sms", "csv", "bill"]
    filename: str | None
    status: Literal["open", "confirmed"]
    created_at: datetime
    counts: dict[str, int] = Field(description="Rows per status")
    rows: list[ImportRowOut]


class ImportBatchSummary(OutModel):
    id: uuid.UUID
    source: Literal["sms", "csv", "bill"]
    filename: str | None
    status: Literal["open", "confirmed"]
    created_at: datetime
    counts: dict[str, int]


class ImportRowPatch(BaseModel):
    amount_paise: Paise | None = None
    spent_on: date | None = None
    merchant: OptionalText(100) = None
    category_id: uuid.UUID | None = None
    status: Literal["ready", "skipped"] | None = Field(
        default=None, description="ready = import it (also overrides 'duplicate') · skipped"
    )


class ConfirmOut(OutModel):
    imported: int
    batch: ImportBatchOut
