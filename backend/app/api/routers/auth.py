from fastapi import APIRouter, Response, status

from app.api.deps import DB, AppSettings, CurrentUser, Now
from app.schemas.auth import (
    AuthOut,
    AuthWithKeyOut,
    ChangePasswordIn,
    DeleteAccountIn,
    LoginIn,
    PasswordConfirmIn,
    RecoverIn,
    RecoveryKeyOut,
    RefreshIn,
    RegisterIn,
    TokenPair,
    UserOut,
    UserPatch,
)
from app.services import auth as auth_service
from app.services.common import patch_values

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=AuthWithKeyOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, db: DB, settings: AppSettings, now: Now):
    user, tokens, key = auth_service.register(db, body, settings, now)
    return AuthWithKeyOut(
        **tokens.model_dump(), user=UserOut.model_validate(user), recovery_key=key
    )


@router.post("/auth/recover", response_model=AuthWithKeyOut)
def recover(body: RecoverIn, db: DB, settings: AppSettings, now: Now):
    """Forgot password, with the recovery key saved at sign-up."""
    user, tokens, key = auth_service.recover(db, body, settings, now)
    return AuthWithKeyOut(
        **tokens.model_dump(), user=UserOut.model_validate(user), recovery_key=key
    )


@router.post("/auth/login", response_model=AuthOut)
def login(body: LoginIn, db: DB, settings: AppSettings, now: Now):
    user, tokens = auth_service.login(db, body, settings, now)
    return AuthOut(**tokens.model_dump(), user=UserOut.model_validate(user))


@router.post("/auth/refresh", response_model=TokenPair)
def refresh(body: RefreshIn, db: DB, settings: AppSettings, now: Now):
    return auth_service.refresh(db, body.refresh_token, settings, now)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshIn, db: DB, now: Now):
    auth_service.logout(db, body.refresh_token, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut, tags=["me"])
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut, tags=["me"])
def update_me(body: UserPatch, user: CurrentUser, db: DB):
    for key, value in patch_values(body, nullable={"display_name"}).items():
        setattr(user, key, value)
    db.commit()
    return user


@router.post("/me/delete", status_code=status.HTTP_204_NO_CONTENT, tags=["me"])
def delete_me(body: DeleteAccountIn, user: CurrentUser, db: DB, now: Now):
    """Permanently deletes the account and all its data (Play Store account-deletion rule).
    POST rather than DELETE because it carries a password confirmation body."""
    auth_service.delete_account(db, user, body.password, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/password", response_model=TokenPair, tags=["me"])
def change_password(
    body: ChangePasswordIn, user: CurrentUser, db: DB, settings: AppSettings, now: Now
):
    """Signs every other device out; the returned pair keeps this one signed in."""
    return auth_service.change_password(db, user, body, settings, now)


@router.post("/me/recovery-key", response_model=RecoveryKeyOut, tags=["me"])
def new_recovery_key(
    body: PasswordConfirmIn, user: CurrentUser, db: DB, settings: AppSettings, now: Now
):
    """A new recovery key; the old one stops working."""
    key = auth_service.replace_recovery_key(db, user, body.password, settings, now)
    return RecoveryKeyOut(recovery_key=key)
