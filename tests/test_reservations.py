"""Tests for reservation (POST /seats/{seat_id}/reserve) and GET /seats/{id}."""

from sqlalchemy import func, select

from app.models.customer import Customer
from app.models.order import Order


def test_reserve_success(client, seeded_small):
    # Seat 50 (A50) is unreserved.
    resp = client.post(
        "/seats/50/reserve",
        json={"customer_name": "Alice Smith", "customer_email": "alice@example.com"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["ok"] is True
    assert body["seat_id"] == 50
    assert body["customer_name"] == "Alice Smith"
    assert body["customer_email"] == "alice@example.com"
    assert body["order_id"] > 0
    assert body["customer_id"] > 0


def test_reserve_creates_order_and_customer(client, seeded_small, engine):
    client.post(
        "/seats/49/reserve",
        json={"customer_name": "Bob", "customer_email": "bob@example.com"},
    )
    with engine.connect() as conn:
        orders = conn.execute(
            select(func.count()).select_from(Order).where(Order.seat_id == 49)
        ).scalar_one()
        customers = conn.execute(
            select(func.count()).select_from(Customer).where(Customer.email == "bob@example.com")
        ).scalar_one()
    assert orders == 1
    assert customers == 1


def test_reserve_duplicate_conflicts(client, seeded_small):
    payload = {"customer_name": "Alice", "customer_email": "alice2@example.com"}
    first = client.post("/seats/48/reserve", json=payload)
    assert first.status_code == 201
    second = client.post("/seats/48/reserve", json=payload)
    assert second.status_code == 409
    assert second.json()["detail"] == "Seat already reserved"


def test_reserve_nonexistent_seat(client, seeded_small):
    resp = client.post(
        "/seats/999999/reserve",
        json={"customer_name": "X", "customer_email": "x@example.com"},
    )
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Seat not found"


def test_reserve_missing_email_returns_422(client, seeded_small):
    resp = client.post("/seats/47/reserve", json={"customer_name": "NoEmail"})
    assert resp.status_code == 422


def test_reserve_missing_name_returns_422(client, seeded_small):
    resp = client.post("/seats/47/reserve", json={"customer_email": "noname@example.com"})
    assert resp.status_code == 422


def test_get_or_create_single_customer(client, seeded_small, engine):
    # Two different seats, same customer email -> one customer row.
    r1 = client.post(
        "/seats/46/reserve",
        json={"customer_name": "Carol", "customer_email": "carol@example.com"},
    )
    r2 = client.post(
        "/seats/45/reserve",
        json={"customer_name": "Carol", "customer_email": "carol@example.com"},
    )
    assert r1.status_code == 201 and r2.status_code == 201
    with engine.connect() as conn:
        customers = conn.execute(
            select(func.count()).select_from(Customer).where(Customer.email == "carol@example.com")
        ).scalar_one()
    assert customers == 1
    # both orders reference the same customer_id
    with engine.connect() as conn:
        ids = conn.execute(
            select(Order.customer_id).where(Order.seat_id.in_([45, 46]))
        ).scalars().all()
    assert len(set(ids)) == 1


def test_get_seat_after_reserve(client, seeded_small):
    client.post(
        "/seats/44/reserve",
        json={"customer_name": "Dave", "customer_email": "dave@example.com"},
    )
    resp = client.get("/seats/44")
    assert resp.status_code == 200
    body = resp.json()
    assert body["reserved"] is True
    assert body["order"]["customer_email"] == "dave@example.com"
