from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import update, select, func
from seller.models import bookings, events

def request(client, headers, event, key, quantity=1):
    return client.post("/api/bookings", headers={**headers, "Idempotency-Key":key},
                       json={"event_id":event["id"],"quantity":quantity})

def available(client, event):
    return next(e["available"] for e in client.get("/api/events").json() if e["id"] == event["id"])

def test_auth_and_access(client, buyer, event):
    assert client.get("/api/bookings").status_code == 401
    assert client.post("/api/events", headers=buyer, json={**event, "starts_at":"2999-01-01T00:00:00Z"}).status_code == 403
    assert client.post("/api/auth/register", json={"name":"Other","email":"buyer@example.com","password":"strongpassword"}).status_code == 409
    assert client.post("/api/auth/login", json={"email":"buyer@example.com","password":"wrong"}).status_code == 401

def test_reserve_confirm_cancel(client, buyer, event):
    booking = request(client,buyer,event,"one",3).json()
    assert booking["status"] == "reserved"
    assert booking["total_cents"] == 149700
    assert available(client,event) == 17
    path = f"/api/bookings/{booking['id']}"
    assert client.post(path+"/confirm",headers=buyer).json()["status"] == "confirmed"
    assert client.post(path+"/confirm",headers=buyer).json()["status"] == "confirmed"
    assert available(client,event) == 17
    assert client.post(path+"/cancel",headers=buyer).json()["status"] == "cancelled"
    assert client.post(path+"/cancel",headers=buyer).json()["status"] == "cancelled"
    assert available(client,event) == 20
    assert client.post(path+"/confirm",headers=buyer).status_code == 409

def test_expiration_and_retry(client,buyer,event):
    booking = request(client,buyer,event,"expiry",4).json()
    with client.app.state.engine.begin() as conn:
        conn.execute(update(bookings).where(bookings.c.id==booking["id"]).values(expires_at=0))
    assert client.post(f"/api/bookings/{booking['id']}/confirm",headers=buyer).status_code == 409
    assert available(client,event) == 20
    assert request(client,buyer,event,"expiry",4).json()["status"] == "expired"

def test_other_user_cannot_mutate(client,buyer,event):
    booking = request(client,buyer,event,"owner").json()
    other = client.post("/api/auth/register",json={"name":"Other","email":"other@example.com","password":"otherpassword"}).json()
    h = {"Authorization":"Bearer "+other["token"]}
    assert client.post(f"/api/bookings/{booking['id']}/cancel",headers=h).status_code == 404
    assert client.get("/api/bookings",headers=h).json() == []

def test_concurrent_no_oversell(client,buyer,event):
    with ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(lambda i: request(client,buyer,event,f"race-{i}"), range(100)))
    assert sum(r.status_code == 201 for r in results) == 20
    assert sum(r.status_code == 409 for r in results) == 80
    assert available(client,event) == 0
    with client.app.state.engine.begin() as conn:
        sold = conn.execute(select(func.sum(bookings.c.quantity)).where(bookings.c.event_id==event["id"])).scalar()
        assert sold == 20

def test_concurrent_idempotency(client,buyer,event):
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda _: request(client,buyer,event,"same",2), range(24)))
    assert all(r.status_code == 201 for r in results)
    assert len({r.json()["id"] for r in results}) == 1
    assert available(client,event) == 18
    assert request(client,buyer,event,"same",3).status_code == 409

def test_cancel_confirm_race(client,buyer,event):
    booking = request(client,buyer,event,"race",3).json()
    path = f"/api/bookings/{booking['id']}"
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda i: client.post(path+("/cancel" if i%2 else "/confirm"),headers=buyer),range(24)))
    assert all(r.status_code in (200,409) for r in results)
    assert available(client,event)==20
    assert client.get("/api/bookings",headers=buyer).json()[0]["status"]=="cancelled"

def test_validation(client,buyer,event):
    assert request(client,buyer,event,"bad",0).status_code == 422
    assert request(client,buyer,event,"large",11).status_code == 422
    assert client.post("/api/bookings",headers=buyer,json={"event_id":event["id"],"quantity":1}).status_code == 422
