"""Tests for available-seat listing and GET /seats/{id}.

seeded_small = one event with 50 seats (A1..A50), 3 reserved (A1..A3),
so 47 are available.
"""


def test_available_excludes_reserved(client, seeded_small):
    resp = client.get("/events/1/seats/available?limit=1000")
    assert resp.status_code == 200
    body = resp.json()
    assert body["event_id"] == 1
    assert body["count"] == 47  # 50 - 3 reserved
    numbers = [s["seat_number"] for s in body["seats"]]
    assert "A1" not in numbers and "A2" not in numbers and "A3" not in numbers
    # stable ordering: ascending seat number (string sort)
    assert numbers == sorted(numbers)


def test_available_pagination(client, seeded_small):
    first = client.get("/events/1/seats/available?limit=10&offset=0").json()
    second = client.get("/events/1/seats/available?limit=10&offset=10").json()
    assert first["count"] == 47
    assert len(first["seats"]) == 10
    assert len(second["seats"]) == 10
    # no overlap between pages
    first_ids = {s["id"] for s in first["seats"]}
    second_ids = {s["id"] for s in second["seats"]}
    assert first_ids.isdisjoint(second_ids)
    assert first["seats"][0]["id"] != second["seats"][0]["id"]


def test_available_limit_bounds(client, seeded_small):
    # limit above the max (1000) is rejected by validation
    resp = client.get("/events/1/seats/available?limit=1001")
    assert resp.status_code == 422
    # limit=0 is rejected (ge=1)
    resp = client.get("/events/1/seats/available?limit=0")
    assert resp.status_code == 422


def test_available_offset_past_end(client, seeded_small):
    resp = client.get("/events/1/seats/available?limit=10&offset=1000")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 47
    assert body["seats"] == []


def test_available_nonexistent_event(client):
    resp = client.get("/events/999999/seats/available")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Event not found"


def test_get_seat_unreserved(client, seeded_small):
    resp = client.get("/seats/50")  # A50, unreserved
    assert resp.status_code == 200
    body = resp.json()
    assert body["seat_number"] == "A50"
    assert body["reserved"] is False
    assert body["order"] is None


def test_get_seat_reserved(client, seeded_small):
    resp = client.get("/seats/1")  # A1, reserved by seed
    assert resp.status_code == 200
    body = resp.json()
    assert body["reserved"] is True
    assert body["order"] is not None
    assert body["order"]["customer_name"] == "Seed Customer"
    assert body["order"]["customer_email"] == "seed@example.com"


def test_get_seat_not_found(client):
    resp = client.get("/seats/999999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Seat not found"
