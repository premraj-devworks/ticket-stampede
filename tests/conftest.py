import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from seller.main import create_app
from seller.models import metadata

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-admin-password")
    url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    app = create_app(url, "test-secret-at-least-32-characters-long", hold_seconds=300)
    if os.getenv("TEST_DATABASE_URL"):
        metadata.drop_all(app.state.engine)
    with TestClient(app) as c:
        yield c
    if os.getenv("TEST_DATABASE_URL"):
        metadata.drop_all(app.state.engine)

@pytest.fixture
def buyer(client):
    response = client.post("/api/auth/register", json={"name":"Prem", "email":"buyer@example.com","password":"strongpassword"})
    assert response.status_code == 201
    return {"Authorization": "Bearer " + response.json()["token"]}

@pytest.fixture
def event(client):
    from datetime import datetime, timedelta, timezone
    token = client.post("/api/auth/login", json={"email":"admin@example.com","password":"test-admin-password"}).json()["token"]
    response = client.post("/api/events", headers={"Authorization":"Bearer "+token}, json={
        "title":"Test Event", "category":"Tech", "venue":"Coimbatore",
        "starts_at":(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),
        "price_cents":49900,"capacity":20})
    assert response.status_code == 201, response.text
    return response.json()
