"""Database-level constraint tests (checked directly in PostgreSQL).

These prove the invariants are enforced by the database, not just by application
logic:
  * seats: UNIQUE(event_id, seat_number)
  * orders: UNIQUE(seat_id)  -> at most one order per seat
  * orders: foreign keys to seats and customers
"""

import pytest
from sqlalchemy import exc, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.event import Event
from app.models.order import Order
from app.models.seat import Seat


def _insert_event(session: Session, event_id: int, name: str = "Test Event"):
    session.execute(
        text(
            "INSERT INTO events (id, name, location, event_date, created_at) "
            "VALUES (:id, :name, 'Test Loc', now(), now()) "
            "ON CONFLICT (id) DO NOTHING"
        ),
        {"id": event_id, "name": name},
    )
    session.flush()


def test_unique_seat_number_within_event(engine, clean_db):
    with Session(engine) as session:
        _insert_event(session, 1)
        session.execute(
            pg_insert(Seat).values(event_id=1, seat_number="A1")
        )
        session.flush()
    # A second seat with the same (event_id, seat_number) must fail.
    with pytest.raises(exc.IntegrityError):
        with Session(engine) as session:
            session.execute(
                pg_insert(Seat).values(event_id=1, seat_number="A1")
            )
            session.flush()


def test_same_seat_number_allowed_in_other_event(engine, clean_db):
    from tests.conftest import seed_event_with_seats

    # Event 1 gets seat A1.
    event1_id = seed_event_with_seats(engine, "Event One", 1)
    # Event 2 gets no seats from the seeder; we add A1 manually.
    with Session(engine) as session:
        _insert_event(session, 2, "Event Two")
        session.flush()
        event2_id = session.execute(
            select(Event.id).where(Event.name == "Event Two")
        ).scalar_one()
        # A1 in event 2 must be allowed even though A1 exists in event 1,
        # because the unique constraint is on (event_id, seat_number).
        session.execute(
            pg_insert(Seat).values(event_id=event2_id, seat_number="A1")
        )
        session.commit()


def test_unique_order_per_seat(engine, clean_db):
    with Session(engine) as session:
        _insert_event(session, 1)
        session.execute(
            pg_insert(Seat).values(event_id=1, seat_number="A1")
        )
        session.flush()
        seat_id = session.execute(
            select(Seat.id).where(Seat.event_id == 1, Seat.seat_number == "A1")
        ).scalar_one()
        session.execute(
            pg_insert(Customer).values(full_name="C1", email="c1@example.com")
        )
        session.flush()
        customer_id = session.execute(
            select(Customer.id).where(Customer.email == "c1@example.com")
        ).scalar_one()
        session.execute(
            pg_insert(Order).values(seat_id=seat_id, customer_id=customer_id)
        )
        session.flush()
    with pytest.raises(exc.IntegrityError):
        with Session(engine) as session:
            session.execute(
                pg_insert(Customer).values(full_name="C2", email="c2@example.com")
            )
            session.flush()
            customer2_id = session.execute(
                select(Customer.id).where(Customer.email == "c2@example.com")
            ).scalar_one()
            session.execute(
                pg_insert(Order).values(seat_id=seat_id, customer_id=customer2_id)
            )
            session.flush()


def test_order_fk_seat(engine, clean_db):
    with pytest.raises(exc.IntegrityError):
        with Session(engine) as session:
            _insert_event(session, 1)
            session.execute(
                pg_insert(Customer).values(full_name="C3", email="c3@example.com")
            )
            session.flush()
            customer_id = session.execute(
                select(Customer.id).where(Customer.email == "c3@example.com")
            ).scalar_one()
            session.execute(
                pg_insert(Order).values(seat_id=999999, customer_id=customer_id)
            )
            session.flush()


def test_order_fk_customer(engine, clean_db):
    with pytest.raises(exc.IntegrityError):
        with Session(engine) as session:
            _insert_event(session, 1)
            session.execute(
                pg_insert(Seat).values(event_id=1, seat_number="A1")
            )
            session.flush()
            seat_id = session.execute(
                select(Seat.id).where(Seat.event_id == 1, Seat.seat_number == "A1")
            ).scalar_one()
            session.execute(
                pg_insert(Order).values(seat_id=seat_id, customer_id=999999)
            )
            session.flush()


def test_customer_email_unique(engine, clean_db):
    with Session(engine) as session:
        session.execute(
            pg_insert(Customer).values(full_name="D1", email="dup@example.com")
        )
        session.commit()
    with pytest.raises(exc.IntegrityError):
        with Session(engine) as session:
            session.execute(
                pg_insert(Customer).values(full_name="D2", email="dup@example.com")
            )
            session.flush()
