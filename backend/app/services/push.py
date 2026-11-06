"""Server push for installed builds (Phase 5D), via Expo's push service.

Privacy: the push carries no amounts, only "☀️ Good morning / See what's safe to spend today."
The detailed summary is scheduled on the phone itself. The server only pushes on days the phone
hasn't covered (`local_until` < today), so nobody gets two morning notifications.

Run `python -m app.cli send-morning-push` once an hour (cron / a scheduler in Phase 6).
"""

from dataclasses import dataclass
from datetime import datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.cycle import local_date
from app.domain.morning import GENERIC_PUSH_BODY, GENERIC_PUSH_TITLE
from app.models import Device, User
from app.schemas.notify import DeviceIn
from app.services.expenses import tz_of

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
BATCH = 100  # Expo's limit per request


def register(db: Session, user: User, data: DeviceIn) -> Device:
    """Upsert by token. A token that moves to another account (sign-out, sign-in) follows it."""
    device = db.scalar(select(Device).where(Device.token == data.token))
    if device is None:
        device = Device(token=data.token)
        db.add(device)
    device.user_id = user.id
    device.platform = data.platform
    device.morning_hour = data.morning_hour
    device.local_until = data.local_until
    db.commit()
    db.refresh(device)
    return device


def unregister(db: Session, user: User, token: str) -> None:
    device = db.scalar(select(Device).where(Device.token == token, Device.user_id == user.id))
    if device is not None:
        db.delete(device)
        db.commit()


def due_devices(db: Session, now: datetime) -> list[Device]:
    """Phones whose owner's local hour is their morning hour, not yet pushed today, and not
    already covered by the phone's own scheduled summary."""
    out = []
    rows = db.execute(
        select(Device, User)
        .join(User, User.id == Device.user_id)
        .where(Device.morning_hour.is_not(None))
    ).all()
    for device, user in rows:
        local = now.astimezone(tz_of(user))
        today = local.date()
        if local.hour != device.morning_hour or device.last_sent_on == today:
            continue
        if device.local_until is not None and device.local_until >= today:
            continue
        out.append(device)
    return out


@dataclass(frozen=True)
class PushResult:
    sent: int
    failed: int
    removed: int  # tokens Expo says are no longer registered


def send_morning(db: Session, now: datetime, client: httpx.Client) -> PushResult:
    devices = due_devices(db, now)
    sent = failed = removed = 0
    for i in range(0, len(devices), BATCH):
        batch = devices[i : i + BATCH]
        messages = [
            {
                "to": d.token,
                "title": GENERIC_PUSH_TITLE,
                "body": GENERIC_PUSH_BODY,
                "sound": "default",
                "data": {"open": "home"},
            }
            for d in batch
        ]
        try:
            response = client.post(EXPO_PUSH_URL, json=messages, timeout=15)
            response.raise_for_status()
            tickets = response.json().get("data", [])
        except (httpx.HTTPError, ValueError):
            failed += len(batch)
            continue
        for device, ticket in zip(batch, tickets, strict=False):
            if ticket.get("status") == "ok":
                device.last_sent_on = local_date(now, tz_of(db.get(User, device.user_id)))
                sent += 1
            elif (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
                db.delete(device)
                removed += 1
            else:
                failed += 1
        failed += max(0, len(batch) - len(tickets))
    db.commit()
    return PushResult(sent=sent, failed=failed, removed=removed)
