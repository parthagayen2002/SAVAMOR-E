import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser
from app.schemas.category import CategoryCreate, CategoryOut, CategoryPatch
from app.services import categories as service

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(user: CurrentUser, db: DB, include_archived: bool = False):
    return service.list_categories(db, user, include_archived)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(body: CategoryCreate, user: CurrentUser, db: DB):
    return service.create(db, user, body)


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(category_id: uuid.UUID, body: CategoryPatch, user: CurrentUser, db: DB):
    return service.update(db, user, category_id, body)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_category(category_id: uuid.UUID, user: CurrentUser, db: DB):
    service.archive(db, user, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
