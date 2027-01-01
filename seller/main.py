from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os
import time
from uuid import uuid4
import jwt
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, insert, text
from sqlalchemy.exc import IntegrityError
from seller.config import DATABASE_URL, JWT_SECRET, RESERVATION_SECONDS
from seller.database import make_engine
from seller.models import metadata, users, events, bookings
from seller.security import hash_password, verify_password, make_token, read_token
from seller.service import BookingError, row, reserve, change_booking, expire_all

class Register(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    @field_validator("email")
    @classmethod
    def email_valid(cls, value):
        value = value.strip().lower()
        if value.count("@") != 1 or any(ch.isspace() for ch in value) or "." not in value.split("@")[1]:
            raise ValueError("Enter a valid email address")
        return value
    @field_validator("name")
    @classmethod
    def name_valid(cls, value):
        if not value.strip():
            raise ValueError("Name is required")
        return value.strip()

class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)

class EventInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=40)
    venue: str = Field(min_length=1, max_length=120)
    starts_at: datetime
    price_cents: int = Field(ge=0, le=100_000_000)
    capacity: int = Field(ge=1, le=1_000_000)
    @field_validator("starts_at")
    @classmethod
    def future_date(cls, value):
        if value.tzinfo is None or value <= datetime.now(timezone.utc):
            raise ValueError("Event must start in the future; include a timezone")
        return value

class Reservation(BaseModel):
    event_id: str = Field(min_length=1, max_length=36)
    quantity: int = Field(ge=1, le=10)

def public_user(user):
    return {k: user[k] for k in ("id", "email", "name", "role")}

def create_app(database_url=DATABASE_URL, secret=JWT_SECRET, hold_seconds=RESERVATION_SECONDS, seed=False):
    if hold_seconds < 1:
        raise ValueError("Reservation duration must be positive")
    engine = make_engine(database_url)
    @asynccontextmanager
    async def lifespan(_):
        metadata.create_all(engine)
        with engine.begin() as conn:
            email = os.getenv("ADMIN_EMAIL", "").strip().lower()
            password = os.getenv("ADMIN_PASSWORD", "")
            if email and password and not row(conn.execute(select(users).where(users.c.email == email))):
                if len(password) < 12:
                    raise RuntimeError("ADMIN_PASSWORD must have at least 12 characters")
                conn.execute(insert(users).values(id=str(uuid4()), email=email, name="Administrator",
                             password_hash=hash_password(password), role="admin"))
            if seed and not conn.execute(select(events.c.id).limit(1)).first():
                now = int(time.time())
                for title, category, venue, days, price, capacity in [
                    ("After Hours: Live Sessions", "Music", "The Foundry, Coimbatore", 12, 79900, 120),
                    ("Code & Coffee Summit", "Tech", "PSG Convention Centre", 16, 39900, 200),
                    ("City Lights Comedy", "Comedy", "Studio 44, Coimbatore", 19, 49900, 80),
                    ("The Weekend Derby", "Sports", "City Arena, Coimbatore", 23, 59900, 150),
                ]:
                    conn.execute(insert(events).values(id=str(uuid4()), title=title, category=category,
                        venue=venue, starts_at=now+days*86400, price_cents=price, capacity=capacity, available=capacity))
        yield
        engine.dispose()

    app = FastAPI(title="Ticket Stampede", version="1.0.0", lifespan=lifespan)
    app.state.engine = engine
    # Same-origin UI and API via Vite/Nginx. No permissive CORS required.
    @app.exception_handler(BookingError)
    async def booking_error(_, exc):
        return JSONResponse(status_code=exc.status, content={"detail": exc.detail})

    def current_user(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Authentication required")
        try:
            user_id = read_token(authorization[7:], secret)
        except jwt.InvalidTokenError:
            raise HTTPException(401, "Invalid or expired token")
        with engine.begin() as conn:
            user = row(conn.execute(select(users).where(users.c.id == user_id)))
        if not user:
            raise HTTPException(401, "Account not found")
        return user

    def admin(user=Depends(current_user)):
        if user["role"] != "admin":
            raise HTTPException(403, "Administrator access required")
        return user

    @app.get("/")
    @app.get("/api/health")
    def root():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"message": "Seller service is running"}

    @app.post("/api/auth/register", status_code=201)
    def register(body: Register):
        user = dict(id=str(uuid4()), name=body.name, email=body.email,
                    role="buyer", password_hash=hash_password(body.password))
        try:
            with engine.begin() as conn:
                conn.execute(insert(users).values(**user))
        except IntegrityError:
            raise HTTPException(409, "Email already registered")
        return {"token": make_token(user["id"], secret), "user": public_user(user)}

    @app.post("/api/auth/login")
    def login(body: Login):
        with engine.begin() as conn:
            user = row(conn.execute(select(users).where(users.c.email == body.email.strip().lower())))
        if not user or not verify_password(body.password, user["password_hash"]):
            raise HTTPException(401, "Invalid email or password")
        return {"token": make_token(user["id"], secret), "user": public_user(user)}

    @app.get("/api/auth/me")
    def me(user=Depends(current_user)):
        return public_user(user)

    @app.get("/api/events")
    def list_events():
        with engine.begin() as conn:
            expire_all(conn, int(time.time()))
            return [dict(r) for r in conn.execute(select(events).order_by(events.c.starts_at)).mappings()]

    @app.post("/api/events", status_code=201)
    def create_event(body: EventInput, _=Depends(admin)):
        data = body.model_dump()
        data.update(id=str(uuid4()), starts_at=int(body.starts_at.timestamp()), available=body.capacity)
        with engine.begin() as conn:
            conn.execute(insert(events).values(**data))
        return data

    @app.post("/api/bookings", status_code=201)
    def create_booking(body: Reservation, user=Depends(current_user),
                       idempotency_key: str = Header(min_length=1, max_length=100)):
        with engine.begin() as conn:
            return reserve(conn, user["id"], body.event_id, body.quantity, idempotency_key, hold_seconds)

    @app.get("/api/bookings")
    def list_bookings(user=Depends(current_user)):
        with engine.begin() as conn:
            expire_all(conn, int(time.time()))
            result = conn.execute(select(bookings, events.c.title, events.c.venue, events.c.starts_at)
                .join(events, bookings.c.event_id == events.c.id)
                .where(bookings.c.user_id == user["id"]).order_by(bookings.c.created_at.desc()))
            return [dict(r) for r in result.mappings()]

    @app.post("/api/bookings/{booking_id}/confirm")
    def confirm(booking_id: str, user=Depends(current_user)):
        with engine.begin() as conn:
            booking = change_booking(conn, user["id"], booking_id, "confirm")
        if booking["status"] != "confirmed":
            raise HTTPException(409, "Reservation is no longer active")
        return booking

    @app.post("/api/bookings/{booking_id}/cancel")
    def cancel(booking_id: str, user=Depends(current_user)):
        with engine.begin() as conn:
            return change_booking(conn, user["id"], booking_id, "cancel")

    return app

app = create_app(seed=os.getenv("SEED_DEMO", "true").lower() == "true")
