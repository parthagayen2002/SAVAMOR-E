import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.schemas.imports import (
    BillImportIn,
    ConfirmOut,
    CsvImportIn,
    ImportBatchOut,
    ImportBatchSummary,
    ImportRowPatch,
    NaturalIn,
    NaturalOut,
    SmsImportIn,
)
from app.services import imports

router = APIRouter(tags=["imports"])


@router.post("/parse/natural", response_model=NaturalOut)
def parse_natural(body: NaturalIn, user: CurrentUser, db: DB, now: Now):
    """Typed shorthand ("chai 20, auto 80 yesterday") → drafts. Nothing is saved: the app shows
    the drafts and saves the confirmed ones with POST /expenses/bulk (source "nl")."""
    return imports.parse_text(db, user, body.text, now)


@router.post("/imports/sms", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
def import_sms(body: SmsImportIn, user: CurrentUser, db: DB, now: Now):
    """Pasted or shared bank SMS (no READ_SMS permission, D7) → rows to review."""
    return imports.to_out(db, imports.create_from_sms(db, user, body.text, now))


@router.post("/imports/csv", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
def import_csv(body: CsvImportIn, user: CurrentUser, db: DB, now: Now):
    """A bank statement CSV (its text) → rows to review."""
    return imports.to_out(db, imports.create_from_csv(db, user, body.filename, body.content, now))


@router.post("/imports/bill", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
def import_bill(body: BillImportIn, user: CurrentUser, db: DB, now: Now):
    """The text of one photographed bill, read on the phone → one row to review (D34). The photo
    itself never reaches the server."""
    return imports.to_out(db, imports.create_from_bill(db, user, body.text, now))


@router.get("/imports", response_model=list[ImportBatchSummary])
def list_imports(user: CurrentUser, db: DB):
    return imports.list_batches(db, user)


@router.get("/imports/{batch_id}", response_model=ImportBatchOut)
def get_import(batch_id: uuid.UUID, user: CurrentUser, db: DB):
    return imports.get_batch(db, user, batch_id)


@router.patch("/imports/{batch_id}/rows/{row_id}", response_model=ImportBatchOut)
def patch_row(
    batch_id: uuid.UUID,
    row_id: uuid.UUID,
    body: ImportRowPatch,
    user: CurrentUser,
    db: DB,
    now: Now,
):
    return imports.patch_row(db, user, batch_id, row_id, body, now)


@router.post("/imports/{batch_id}/confirm", response_model=ConfirmOut)
def confirm(batch_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    """Save every 'ready' row as an expense. Safe to repeat."""
    return imports.confirm(db, user, batch_id, now)


@router.delete("/imports/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard(batch_id: uuid.UUID, user: CurrentUser, db: DB):
    imports.discard(db, user, batch_id)
    return Response(status_code=204)
