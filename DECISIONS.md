# Engineering decisions

## Inventory correctness
PostgreSQL is the source of truth. Each event has capacity and available count.
A reservation acquires a row lock with SELECT FOR UPDATE, releases expired holds,
checks stock, atomically decrements stock, then creates the booking in the same
transaction. All mutations lock the event before manipulating its bookings.
An atomic conditional stock update and database CHECK constraints provide defense
in depth. Never keep a database transaction open during payment.

The invariant is available + reserved + confirmed = capacity, where reserved
includes unreclaimed expired holds until the next relevant transaction. An expired
reservation is reclaimed lazily during reads and mutations. The countdown in the
browser is informational: the server timestamp is authoritative.

SQLite uses BEGIN IMMEDIATE rather than row locks; it is a convenient local
fallback, not a high-concurrency production substitute.

## Idempotency and payment
The booking key is uniquely scoped to the buyer and event. Identical retries return
the original booking; inconsistent quantities are rejected. A successful confirm is
idempotent; cancellation and expiry release stock only once. Confirm/cancel races
are serialized. Confirmed bookings can be cancelled before the event begins.
Payment is explicitly simulated; there is no external payment processor or refund.

## Security
Passwords use salted PBKDF2-SHA256 with 600,000 iterations; signed JWTs expire after
one hour. Buyers can access only their own bookings. Event creation requires admin
role, created via environment configuration rather than public sign-up.
All persisted data is parameterized using SQLAlchemy Core. By default local
development can use an ephemeral JWT key; production must supply a strong key.
The demo has no TLS termination, distributed rate limiter, email verification,
account recovery or billing integration; add these before public production use.

## Why no Redis?
A second source of truth introduces synchronization risks. A short PostgreSQL
transaction is sufficient for this baseline. Redis can later support rate limiting,
read caching or an admission queue, without owning inventory.

## Scaling boundaries
Stock is serialized per event, not globally on PostgreSQL during reservation.
The listing endpoints sweep all events in stable ID order; on a large catalog,
replace that with indexed background expiry workers and paginated read models.
Use migration tooling, observability, connection pooling and multi-instance
deployment testing before running a public service.
