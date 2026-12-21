"""Tests for the events endpoints (GET /events, GET /events/{id})."""


def test_list_events_empty(client):
    resp = client.get("/events")
    assert resp.status_code == 200
    body = resp.json()
    assert "events" in body
    assert body["events"] == []


def test_list_events(client, seeded_small):
    resp = client.get("/events")
    assert resp.status_code == 200
    events = resp.json()["events"]
    assert len(events) == 1
    assert events[0]["name"] == "Test Event"
    assert events[0]["location"] == "Test Location"
    assert "id" in events[0]
    assert "event_date" in events[0]


def test_get_event(client, seeded_small):
    resp = client.get("/events/1")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Test Event"


def test_get_event_not_found(client):
    resp = client.get("/events/999999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Event not found"


def test_list_events_multiple(client, engine):
    from tests.conftest import seed_event_with_seats

    seed_event_with_seats(engine, "Event A", 5)
    seed_event_with_seats(engine, "Event B", 5)
    resp = client.get("/events")
    assert resp.status_code == 200
    names = {e["name"] for e in resp.json()["events"]}
    assert names == {"Event A", "Event B"}
