"""Burst test against a running demo API using only the standard library.

Creates a fresh event and buyer, so never point this at production.
Requires admin credentials and a reachable demo backend.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import json
import os
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4

def call(base, path, data=None, token=None, key=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    try:
        with urlopen(Request(base + path, headers=headers, data=json.dumps(data).encode() if data is not None else None), timeout=60) as r:
            return r.status, json.load(r)
    except HTTPError as exc:
        return exc.code, json.load(exc)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8000/api")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--tickets", type=int, default=50)
    parser.add_argument("--workers", type=int, default=32)
    args = parser.parse_args()
    if not 1 <= args.tickets <= args.requests <= 10000 or not 1 <= args.workers <= 100:
        parser.error("Require 1 <= tickets <= requests <= 10000 and 1 <= workers <= 100")
    status, admin = call(args.base, "/auth/login", {"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    if status != 200:
        raise SystemExit(f"Admin login failed: {status}")
    suffix = uuid4().hex[:12]
    status, event = call(args.base, "/events", {"title": "Concurrency demo "+suffix, "category": "Test",
        "venue":"Demo Lab", "starts_at":(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        "price_cents":100, "capacity":args.tickets}, admin["token"])
    if status != 201:
        raise SystemExit(f"Event creation failed: {status}")
    status, buyer = call(args.base, "/auth/register", {"name":"Load test", "email":suffix+"@example.com","password":uuid4().hex})
    if status != 201:
        raise SystemExit(f"Buyer creation failed: {status}")
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda i: call(args.base, "/bookings",
            {"event_id":event["id"],"quantity":1}, buyer["token"], str(i))[0], range(args.requests)))
    elapsed = time.perf_counter()-start
    status, catalog = call(args.base, "/events")
    remaining = next(e["available"] for e in catalog if e["id"]==event["id"])
    accepted, rejected = results.count(201), results.count(409)
    print(json.dumps({"requests":args.requests,"accepted":accepted,"rejected":rejected,
         "other_errors":args.requests-accepted-rejected,"available":remaining,"seconds":round(elapsed,3)},indent=2))
    if accepted!=args.tickets or rejected!=args.requests-args.tickets or remaining!=0:
        raise SystemExit("Stock invariant failed")
if __name__ == "__main__":
    main()
