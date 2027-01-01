"""Runtime settings; environment variables override .env."""
import os
import secrets
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ticket-stampede.db")
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
RESERVATION_SECONDS = int(os.getenv("RESERVATION_SECONDS", "300"))
