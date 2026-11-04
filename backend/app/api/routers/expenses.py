import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DB, CurrentUser, Now
from app.domain.enums import ExpenseKind
from app.schemas.expense import (
    ExpenseBulkCreate,
    ExpenseCreate,
    ExpenseOut,
    ExpensePage,
    ExpensePatch,
    NameCount,
)
from app.services import expenses as service
from app.services.expenses import ExpenseFilters, to_out, tz_of

router = APIRouter(tags=["expenses"])


def filters(
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to", description="Inclusive")] = None,
    category_id: Annotated[list[uuid.UUID] | None, Query()] = None,
    kind: ExpenseKind | None = None,
    tag: Annotated[str | None, Query(max_length=30)] = None,
    merchant: Annotated[str | None, Query(max_length=100)] = None,
    q: Annotated[str | None, Query(max_length=100, description="Search merchant and note")] = None,
    min_amount_paise: Annotated[int | None, Query(ge=0)] = None,
    max_amount_paise: Annotated[int | None, Query(ge=0)] = None,
) -> ExpenseFilters:
    return ExpenseFilters(
        date_from, date_to, category_id, kind, tag, merchant, q, min_amount_paise, max_amount_paise
    )


Filters = Annotated[ExpenseFilters, Depends(filters)]


@router.get("/expenses", response_model=ExpensePage)
def list_expenses(
    user: CurrentUser,
    db: DB,
    f: Filters,
    limit: Annotated[int, Query(ge=1, le=service.MAX_PAGE)] = 50,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
):
    rows, next_cursor = service.list_page(db, user, f, limit, cursor)
    tz = tz_of(user)
    return ExpensePage(items=[to_out(e, tz) for e in rows], next_cursor=next_cursor)


@router.get("/expenses/export.csv", response_class=Response)
def export_expenses(user: CurrentUser, db: DB, f: Filters, now: Now):
    body = service.export_csv(db, user, f)
    stamp = now.astimezone(tz_of(user)).strftime("%Y%m%d")
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="spendahead-expenses-{stamp}.csv"'},
    )


@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(body: ExpenseCreate, user: CurrentUser, db: DB, now: Now):
    return to_out(service.create(db, user, body, now), tz_of(user))


@router.post("/expenses/bulk", response_model=list[ExpenseOut], status_code=status.HTTP_201_CREATED)
def create_expenses_bulk(body: ExpenseBulkCreate, user: CurrentUser, db: DB, now: Now):
    tz = tz_of(user)
    return [to_out(e, tz) for e in service.create_bulk(db, user, body, now)]


@router.get("/expenses/{expense_id}", response_model=ExpenseOut)
def get_expense(expense_id: uuid.UUID, user: CurrentUser, db: DB):
    return to_out(service.get(db, user, expense_id), tz_of(user))


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(expense_id: uuid.UUID, body: ExpensePatch, user: CurrentUser, db: DB, now: Now):
    return to_out(service.update(db, user, expense_id, body, now), tz_of(user))


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: uuid.UUID, user: CurrentUser, db: DB, now: Now):
    service.soft_delete(db, user, expense_id, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/expenses/{expense_id}/restore", response_model=ExpenseOut)
def restore_expense(expense_id: uuid.UUID, user: CurrentUser, db: DB):
    """Undo a delete (the app's "Undo" toast after swipe-to-delete)."""
    return to_out(service.restore(db, user, expense_id), tz_of(user))


@router.get("/merchants", response_model=list[NameCount])
def list_merchants(
    user: CurrentUser,
    db: DB,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    return [NameCount(name=n, count=c) for n, c in service.merchants(db, user, q, limit)]


@router.get("/tags", response_model=list[NameCount])
def list_tags(user: CurrentUser, db: DB):
    return [NameCount(name=n, count=c) for n, c in service.tags(db, user)]
