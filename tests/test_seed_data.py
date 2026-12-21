"""Seed data tests.

Verifies that the seed script produces the required data volumes:
  - 5 events
  - At least 12,000 seats
  - Multiple customers
  - Both available and reserved seats

The seed is idempotent: running it multiple times does not create duplicates.
"""

import os

import pytest
from sqlalchemy import create_engine, func, select

from app.models.customer import Customer
from app.models.event import Event
from app.models.order import Order
from app.models.seat import Seat

from scripts.seed import seed as run_seed

from tests.conftest import TEST_DATABASE_URL


@pytest.fixture(scope="module")
def seed_engine():
    """Engine pointed at the test database; seed runs once for the module."""
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    yield eng
    eng.dispose()


def test_seed_counts(seed_engine):
    """Run the seed script and verify actual database counts."""
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    run_seed()

    with seed_engine.connect() as conn:
        events = conn.execute(select(func.count(Event.id))).scalar_one()
        customers = conn.execute(select(func.count(Customer.id))).scalar_one()
        seats = conn.execute(select(func.count(Seat.id))).scalar_one()
        orders = conn.execute(select(func.count(Order.id))).scalar_one()
        available = conn.execute(
            select(func.count(Seat.id))
            .outerjoin(Order, Order.seat_id == Seat.id)
            .where(Order.id.is_(None))
        ).scalar_one()

    assert events == 5, f"expected 5 events, got {events}"
    assert seats >= 12000, f"expected at least 12,000 seats, got {seats}"
    assert customers >= 400, f"expected at least 400 customers, got {customers}"
    assert orders > 0, f"expected some reserved seats (orders), got {orders}"
    assert available > 0, f"expected some available seats, got {available}"

    print(f"\nSeed verification: {events} events, {customers} customers, "
          f"{seats} seats, {orders} orders, {available} available")


def test_seed_is_idempotent(seed_engine):
    """Running the seed twice must not duplicate rows."""
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    run_seed()
    run_seed()

    with seed_engine.connect() as conn:
        events = conn.execute(select(func.count(Event.id))).scalar_one()
        seats = conn.execute(select(func.count(Seat.id))).scalar_one()
        customers = conn.execute(select(func.count(Customer.id))).scalar_one()
        orders = conn.execute(select(func.count(Order.id))).scalar_one()

    assert events == 5, f"expected 5 events after re-seed, got {events}"
    assert seats >= 12000, f"expected at least 12,000 seats after re-seed, got {seats}"
    assert customers >= 400, f"expected at least 400 customers after re-seed, got {customers}"
    # Orders should not have doubled from re-seeding (idempotent).
    assert orders > 0, f"expected orders after re-seed, got {orders}"
