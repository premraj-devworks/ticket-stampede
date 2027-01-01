from sqlalchemy import (MetaData, Table, Column, Integer, BigInteger, String,
                        ForeignKey, UniqueConstraint, CheckConstraint, Index)

metadata = MetaData()
users = Table("users", metadata,
    Column("id", String(36), primary_key=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("name", String(100), nullable=False),
    Column("password_hash", String(256), nullable=False),
    Column("role", String(12), nullable=False),
    CheckConstraint("role IN ('buyer', 'admin')"))
events = Table("events", metadata,
    Column("id", String(36), primary_key=True),
    Column("title", String(120), nullable=False),
    Column("category", String(40), nullable=False),
    Column("venue", String(120), nullable=False),
    Column("starts_at", BigInteger, nullable=False),
    Column("price_cents", Integer, nullable=False),
    Column("capacity", Integer, nullable=False),
    Column("available", Integer, nullable=False),
    CheckConstraint("capacity > 0"),
    CheckConstraint("price_cents >= 0"),
    CheckConstraint("available >= 0 AND available <= capacity"))
bookings = Table("bookings", metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(36), ForeignKey("users.id"), nullable=False),
    Column("event_id", String(36), ForeignKey("events.id"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("total_cents", BigInteger, nullable=False),
    Column("status", String(16), nullable=False),
    Column("idempotency_key", String(100), nullable=False),
    Column("created_at", BigInteger, nullable=False),
    Column("expires_at", BigInteger, nullable=False),
    UniqueConstraint("user_id", "event_id", "idempotency_key"),
    CheckConstraint("quantity BETWEEN 1 AND 10"),
    CheckConstraint("total_cents >= 0"),
    CheckConstraint("status IN ('reserved','confirmed','cancelled','expired')"))
Index("ix_bookings_event_status_expiration", bookings.c.event_id, bookings.c.status, bookings.c.expires_at)
Index("ix_bookings_user", bookings.c.user_id)
