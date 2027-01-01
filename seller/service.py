"""All stock changes happen under the event row lock in one transaction."""
import time
from uuid import uuid4
from sqlalchemy import select, insert, update, func
from seller.models import events, bookings

class BookingError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail

def row(result):
    value = result.mappings().first()
    return dict(value) if value is not None else None

def lock_event(conn, event_id):
    event = row(conn.execute(select(events).where(events.c.id == event_id).with_for_update()))
    if event is None:
        raise BookingError(404, "Event not found")
    return event

def expire_locked(conn, event_id, now):
    """Caller owns the event lock; release each expired hold exactly once."""
    expired = conn.execute(update(bookings).where(
        bookings.c.event_id == event_id,
        bookings.c.status == "reserved", bookings.c.expires_at <= now
    ).values(status="expired").returning(bookings.c.quantity)).scalars().all()
    if expired:
        conn.execute(update(events).where(events.c.id == event_id)
                     .values(available=events.c.available + sum(expired)))

def expire_all(conn, now):
    event_ids = conn.execute(select(events.c.id).order_by(events.c.id)).scalars().all()
    for event_id in event_ids:
        lock_event(conn, event_id)
        expire_locked(conn, event_id, now)

def reserve(conn, user_id, event_id, quantity, key, hold_seconds):
    lock_event(conn, event_id)
    now = int(time.time())
    expire_locked(conn, event_id, now)
    existing = row(conn.execute(select(bookings).where(
        bookings.c.event_id == event_id, bookings.c.user_id == user_id,
        bookings.c.idempotency_key == key)))
    if existing:
        if existing["quantity"] != quantity:
            raise BookingError(409, "Idempotency key was already used with a different quantity")
        return existing
    event = row(conn.execute(select(events).where(events.c.id == event_id)))
    if event["starts_at"] <= now:
        raise BookingError(409, "Event has already started")
    if event["available"] < quantity:
        raise BookingError(409, "Not enough tickets available")
    result = conn.execute(update(events).where(events.c.id == event_id,
        events.c.available >= quantity).values(available=events.c.available - quantity))
    if result.rowcount != 1:
        raise BookingError(409, "Not enough tickets available")
    booking = dict(id=str(uuid4()), user_id=user_id, event_id=event_id,
        quantity=quantity, total_cents=quantity * event["price_cents"], status="reserved",
        idempotency_key=key, created_at=now, expires_at=min(now + hold_seconds, event["starts_at"]))
    conn.execute(insert(bookings).values(**booking))
    return booking

def change_booking(conn, user_id, booking_id, action):
    # Discover the event before locking it. The booking is reread under the lock.
    found = row(conn.execute(select(bookings).where(
        bookings.c.id == booking_id, bookings.c.user_id == user_id)))
    if not found:
        raise BookingError(404, "Booking not found")
    event = lock_event(conn, found["event_id"])
    now = int(time.time())
    expire_locked(conn, event["id"], now)
    booking = row(conn.execute(select(bookings).where(bookings.c.id == booking_id)))
    if action == "confirm":
        if booking["status"] == "confirmed":
            return booking
        if booking["status"] != "reserved":
            return booking
        status = "confirmed"
    else:
        if booking["status"] in ("cancelled", "expired"):
            return booking
        if now >= event["starts_at"]:
            raise BookingError(409, "Cannot cancel after event starts")
        status = "cancelled"
        conn.execute(update(events).where(events.c.id == event["id"])
                     .values(available=events.c.available + booking["quantity"]))
    conn.execute(update(bookings).where(bookings.c.id == booking_id).values(status=status))
    return {**booking, "status": status}
