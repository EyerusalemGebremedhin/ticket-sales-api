"""Concurrency tests for seat reservations.

These tests prove that two simultaneous reservation requests for the same seat
cannot both succeed. They use the live_server_url fixture which starts a real
uvicorn server against the test database, so the HTTP requests truly run
concurrently with separate database connections.

The core scenario (required by DevConnect):
  - Pick ONE unreserved seat via the API.
  - Fire 2 simultaneous POST /seats/{id}/reserve requests.
  - Exactly one gets HTTP 201, the other gets HTTP 409.
  - Exactly one order exists for that seat in the database.

An extended scenario (50 requests) is also included for extra confidence.
"""

from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from sqlalchemy import create_engine, func, select

from app.models.order import Order
from app.models.seat import Seat

from tests.conftest import TEST_DATABASE_URL


def _reserve(base_url: str, seat_id: int, customer: str) -> int:
    try:
        r = httpx.post(
            f"{base_url}/seats/{seat_id}/reserve",
            json={"customer_name": customer, "customer_email": f"{customer}@example.com"},
            timeout=15.0,
        )
        return r.status_code
    except httpx.RequestError:
        return 0


def _orders_for_seat_url(base_url: str, seat_id: int) -> int:
    """Query the DB directly via a short-lived engine to count orders for a seat."""
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            return conn.execute(
                select(func.count()).select_from(Order).where(Order.seat_id == seat_id)
            ).scalar_one()
    finally:
        eng.dispose()


def _first_available_seat(base_url: str) -> int:
    """Find one unreserved seat by calling the available-seats endpoint."""
    r = httpx.get(f"{base_url}/events/1/seats/available?limit=1", timeout=10.0)
    assert r.status_code == 200, f"available-seats endpoint returned {r.status_code}: {r.text}"
    seats = r.json()["seats"]
    assert len(seats) > 0, "no available seats found for event 1"
    return seats[0]["id"]


def test_two_concurrent_reservations_same_seat(live_server_url):
    """DevConnect requirement: two concurrent reservations of one seat cannot both succeed."""
    base_url = live_server_url
    seat_id = _first_available_seat(base_url)

    statuses = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(_reserve, base_url, seat_id, f"racer{i}") for i in range(2)
        ]
        for f in futures:
            statuses.append(f.result())

    successes = statuses.count(201)
    conflicts = statuses.count(409)
    orders = _orders_for_seat_url(base_url, seat_id)

    assert successes == 1, f"expected exactly 1 success (201), got {successes}"
    assert conflicts == 1, f"expected exactly 1 conflict (409), got {conflicts}"
    assert orders == 1, f"expected exactly 1 order in DB, got {orders}"


def test_fifty_concurrent_reservations_same_seat(live_server_url):
    """Extended stress test: 50 simultaneous requests for one seat."""
    base_url = live_server_url
    seat_id = _first_available_seat(base_url)
    concurrency = 50

    statuses = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [
            pool.submit(_reserve, base_url, seat_id, f"racer{i}")
            for i in range(concurrency)
        ]
        for f in futures:
            statuses.append(f.result())

    successes = statuses.count(201)
    conflicts = statuses.count(409)
    orders = _orders_for_seat_url(base_url, seat_id)

    assert successes == 1, f"expected exactly 1 success (201), got {successes}"
    assert conflicts == concurrency - 1, f"expected {concurrency - 1} conflicts (409), got {conflicts}"
    assert orders == 1, f"expected exactly 1 order in DB, got {orders}"
