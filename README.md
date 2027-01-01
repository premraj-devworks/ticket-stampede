# Ticket Stampede

A full-stack ticket reservation demo built around a single question: **can hundreds
of competing requests acquire limited inventory without overselling?**

## Features
- Browse, search and filter events; see live availability.
- Register and sign in with JWT-protected buyer accounts.
- Reserve 1–10 tickets with a time-limited hold.
- Confirm a simulated payment or cancel a booking.
- View reservations and confirmations with a countdown.
- Admin-only event publication and inventory overview.
- Idempotent reservations, serialized inventory updates, and safe expiry.
- Automated integration/concurrency tests, a burst-load CLI, and Docker Compose.

## Stack
React + Vite · Python/FastAPI · SQLAlchemy · PostgreSQL · Pytest · Docker · GitHub Actions.
SQLite provides a lightweight local development and test fallback.

## Run with Docker (recommended)

1. Copy `.env.example` to `.env`. Set a strong random JWT_SECRET; e.g.
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Optional: set ADMIN_EMAIL and ADMIN_PASSWORD (minimum 12 characters) before
   the first startup to create an administrator. These are not public defaults.
3. Run `docker compose up --build`.
4. Open http://localhost:5173. API docs: http://localhost:8000/docs.

The compose configuration supplies its own internal database URL. Demo events are
seeded on first startup unless SEED_DEMO=false. Use `docker compose down` to stop;
the database volume persists. Do not run `down -v` unless you intend to delete data.

## Run without Docker

In the root directory:
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn seller.main:app --reload --port 8000
```

Without a .env file the service uses a local SQLite database. To use PostgreSQL,
set DATABASE_URL to your own database connection string. Set JWT_SECRET for stable
sessions and optional administrator credentials before starting.

In another terminal:
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The Vite proxy forwards /api to the seller service.

## Reservation workflow

```mermaid
flowchart TD
  A[Buyer selects event and quantity] --> B[POST /api/bookings + Idempotency-Key]
  B --> C[Transaction: lock event row]
  C --> D[Release expired holds and check prior request]
  D --> E{Stock available?}
  E -- No --> F[409 Conflict]
  E -- Yes --> G[Decrement stock and create RESERVED booking]
  G --> H[Commit transaction]
  H --> I{Buyer action}
  I --> J[Confirm simulated payment]
  I --> K[Cancel or expire]
  J --> L[CONFIRMED, stock remains allocated]
  K --> M[CANCELLED / EXPIRED, restore stock once]
```

## API
| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Database connectivity |
| POST | /api/auth/register | Create buyer |
| POST | /api/auth/login | Get JWT |
| GET | /api/auth/me | Current account |
| GET | /api/events | Catalog and availability |
| POST | /api/events | Admin creates event |
| POST | /api/bookings | Create hold; Idempotency-Key required |
| GET | /api/bookings | Own bookings |
| POST | /api/bookings/{id}/confirm | Simulated payment confirmation |
| POST | /api/bookings/{id}/cancel | Cancel and release tickets |

Protected endpoints use Authorization: Bearer &lt;token&gt;. Money is stored in
integer paise, and times in UTC Unix seconds.

## Tests
```bash
python -m pytest -q
# Optional: run the same suite against a dedicated disposable PostgreSQL database.
# WARNING: tests drop all Ticket Stampede tables in TEST_DATABASE_URL.
# Never use the demo/production database URL here.
```
Set TEST_DATABASE_URL before the test command to exercise actual PostgreSQL locks.
The suite includes a 100-request contention test with 20 tickets, duplicate retries,
expiration, cross-user access, confirmation/cancellation races and input validation.
GitHub Actions runs both database modes and the frontend build.

Run the optional burst CLI against a running **demo** server (creates test data):
```bash
# Supply ADMIN_EMAIL and ADMIN_PASSWORD as environment variables.
python -m buyer.load_test --requests 200 --tickets 50 --workers 32
```
Expect 50 accepted, 150 rejected and zero available tickets, with no other errors.

## Scope and limitations
This is a portfolio demonstration, not a production ticketing/payment service.
Payments are simulated; expiration is reclaimed on subsequent relevant requests.
No real payment or refund integration, distributed admission queue, TLS, public
hosting, production migrations or email/account recovery is included. See
[DECISIONS.md](DECISIONS.md) for concurrency trade-offs and scaling plans.
