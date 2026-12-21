"""Seed the ticket_sales database with events, customers, seats and orders.

Idempotent: running it multiple times does not create duplicate events, seats,
customers or orders. Events are matched by name, customers by email, seats by
(event_id, seat_number) and orders by seat_id (all via ON CONFLICT DO NOTHING).

Layout: 5 events with 12,500 seats total, 400 customers, and ~10% of seats
pre-reserved for a realistic available/reserved mix.

Usage:
    DATABASE_URL=postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales \
        python3 scripts/seed.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.event import Event  # noqa: E402
from app.models.order import Order  # noqa: E402
from app.models.seat import Seat  # noqa: E402

ALL_ROWS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# 5 events, 12,500 seats total. seat_rows x seats_per_row exceeds each target.
EVENTS = [
    {
        "name": "DevConnect Keynote",
        "location": "Main Auditorium, Nairobi",
        "days_from_now": 30,
        "seats": 3000,
        "seats_per_row": 120,
    },
    {
        "name": "Backend Workshop",
        "location": "Conference Hall B",
        "days_from_now": 45,
        "seats": 2500,
        "seats_per_row": 100,
    },
    {
        "name": "AI & Data Summit",
        "location": "Ballroom",
        "days_from_now": 60,
        "seats": 2500,
        "seats_per_row": 100,
    },
    {
        "name": "Cloud Native Meetup",
        "location": "Innovation Hub",
        "days_from_now": 75,
        "seats": 2500,
        "seats_per_row": 100,
    },
    {
        "name": "Product Launch Party",
        "location": "Grand Pavilion",
        "days_from_now": 90,
        "seats": 2000,
        "seats_per_row": 80,
    },
]

NUM_CUSTOMERS = 400
RESERVED_EVERY = 10  # reserve every 10th seat per event (~10%)


def _seat_numbers(seats_per_row: int, count: int):
    produced = 0
    for row in ALL_ROWS:
        for num in range(1, seats_per_row + 1):
            if produced >= count:
                return
            yield f"{row}{num}"
            produced += 1


def _ensure_customers(session: Session) -> dict[str, int]:
    """Create deterministic customers if missing; return email -> id."""
    ids: dict[str, int] = {}
    for i in range(NUM_CUSTOMERS):
        email = f"guest{i:03d}@example.com"
        name = f"Guest Visitor {i:03d}"
        row = session.execute(
            select(Customer.id).where(Customer.email == email)
        ).scalar_one_or_none()
        if row is None:
            customer = Customer(full_name=name, email=email)
            session.add(customer)
            session.flush()
            ids[email] = customer.id
        else:
            ids[email] = row
    session.commit()
    return ids


def _ensure_events(session: Session) -> dict[str, int]:
    """Create deterministic events if missing; return name -> id."""
    ids: dict[str, int] = {}
    for spec in EVENTS:
        row = session.execute(
            select(Event.id).where(Event.name == spec["name"])
        ).scalar_one_or_none()
        if row is None:
            event = Event(
                name=spec["name"],
                location=spec["location"],
                event_date=datetime.now(timezone.utc)
                + timedelta(days=spec["days_from_now"]),
            )
            session.add(event)
            session.flush()
            ids[spec["name"]] = event.id
        else:
            ids[spec["name"]] = row
    session.commit()
    return ids


def _ensure_seats(session: Session, event_id: int, spec: dict) -> int:
    """Insert seats for an event (idempotent); return new rows created."""
    new_rows = 0
    for seat_number in _seat_numbers(spec["seats_per_row"], spec["seats"]):
        stmt = (
            pg_insert(Seat)
            .values(event_id=event_id, seat_number=seat_number)
            .on_conflict_do_nothing(constraint="uq_seats_event_id_seat_number")
        )
        if session.execute(stmt).rowcount:
            new_rows += 1
    return new_rows


def _seed_reservations(
    session: Session, customer_ids: list[int]
) -> int:
    """Reserve a deterministic ~1/RESERVED_EVERY of seats per event.

    Idempotent: orders conflict on seat_id and are skipped if already present.
    Returns new orders created this run.
    """
    new_orders = 0
    customer_idx = 0
    for spec in EVENTS:
        event_id = session.execute(
            select(Event.id).where(Event.name == spec["name"])
        ).scalar_one()
        # Deterministic seat numbers to reserve: every RESERVED_EVERY-th seat
        # (i.e. ~10% of each event's seats).
        to_reserve = list(_seat_numbers(spec["seats_per_row"], spec["seats"]))[
            ::RESERVED_EVERY
        ]
        for seat_number in to_reserve:
            seat_id = session.execute(
                select(Seat.id).where(
                    Seat.event_id == event_id, Seat.seat_number == seat_number
                )
            ).scalar_one_or_none()
            if seat_id is None:  # pragma: no cover - seats are seeded first
                continue
            customer_id = customer_ids[customer_idx % len(customer_ids)]
            customer_idx += 1
            stmt = (
                pg_insert(Order)
                .values(seat_id=seat_id, customer_id=customer_id)
                .on_conflict_do_nothing(constraint="uq_orders_seat_id")
            )
            if session.execute(stmt).rowcount:
                new_orders += 1
    session.commit()
    return new_orders


def seed() -> None:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL environment variable is required")

    engine = create_engine(database_url, pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        customer_ids_map = _ensure_customers(session)
        event_ids_map = _ensure_events(session)

        new_seats = 0
        for spec in EVENTS:
            new_seats += _ensure_seats(session, event_ids_map[spec["name"]], spec)
        session.commit()

        customer_ids = list(customer_ids_map.values())
        new_orders = _seed_reservations(session, customer_ids)

        # Ground-truth counts from the database.
        total_seats = session.execute(select(func.count(Seat.id))).scalar_one()
        total_orders = session.execute(select(func.count(Order.id))).scalar_one()
        total_customers = session.execute(select(func.count(Customer.id))).scalar_one()
        total_events = session.execute(select(func.count(Event.id))).scalar_one()

    print(f"Events in DB:            {total_events}")
    print(f"Customers in DB:         {total_customers}")
    print(f"Seats in DB:             {total_seats}")
    print(f"Orders in DB:            {total_orders}")
    print(f"  (reserved seats:       {total_orders}, {total_orders / total_seats:.1%} of seats)")
    print(f"This run -> new seats:   {new_seats}")
    print(f"This run -> new orders:  {new_orders}")
    print("Seed complete.")


if __name__ == "__main__":
    seed()
