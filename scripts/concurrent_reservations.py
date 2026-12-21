"""Demonstrate race-safe reservations against a running server.

Scenario 1 (the core race): pick ONE unreserved seat and fire 50 simultaneous
POST /seats/{id}/reserve requests with different customers. Expected: exactly
one 201 and forty-nine 409, and exactly one order in the database for that seat.

Scenario 2 (independence): fire concurrent reservations for MANY DIFFERENT seats
simultaneously; each seat should get exactly one winner and the reservations
should succeed independently (no cross-seat blocking).

Requires: the API running (BASE_URL) and DATABASE_URL pointing at the seeded DB.

Exit code 0 = all assertions passed, 1 = a check failed.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import create_engine, func, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.order import Order  # noqa: E402
from app.models.seat import Seat  # noqa: E402

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales"
)
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
CONCURRENCY = int(os.getenv("CONCURRENCY", "50"))


def _unreserved_seat_id(engine, event_id: int = 1) -> int:
    with engine.connect() as conn:
        seat_id = conn.execute(
            select(Seat.id)
            .outerjoin(Order, Order.seat_id == Seat.id)
            .where(Seat.event_id == event_id, Order.id.is_(None))
            .order_by(Seat.id)
            .limit(1)
        ).scalar_one()
    return seat_id


def _reserve(seat_id: int, customer: str) -> int:
    try:
        r = httpx.post(
            f"{BASE_URL}/seats/{seat_id}/reserve",
            json={"customer_name": customer, "customer_email": f"{customer}@example.com"},
            timeout=15.0,
        )
        return r.status_code
    except httpx.RequestError:  # pragma: no cover
        return 0


def _orders_for_seat(engine, seat_id: int) -> int:
    with engine.connect() as conn:
        return conn.execute(
            select(func.count()).select_from(Order).where(Order.seat_id == seat_id)
        ).scalar_one()


def scenario_one_seat(engine) -> bool:
    seat_id = _unreserved_seat_id(engine)
    print(f"\n=== Scenario 1: {CONCURRENCY} simultaneous reservations for ONE seat {seat_id} ===")
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        statuses = list(
            pool.map(lambda i: _reserve(seat_id, f"racer{i}"), range(CONCURRENCY))
        )
    successes = statuses.count(201)
    conflicts = statuses.count(409)
    others = len(statuses) - successes - conflicts
    orders = _orders_for_seat(engine, seat_id)

    print(f"status counts: 201={successes} 409={conflicts} other={others}")
    print(f"orders in DB for seat {seat_id}: {orders}")

    ok = (
        successes == 1
        and conflicts == CONCURRENCY - 1
        and others == 0
        and orders == 1
    )
    print("RESULT:", "PASS" if ok else "FAIL")
    return ok


def scenario_multi_seat(engine, seats_count: int = 10, per_seat: int = 5) -> bool:
    print(f"\n=== Scenario 2: concurrent reservations for {seats_count} DIFFERENT seats "
          f"({per_seat} requests each) ===")
    with engine.connect() as conn:
        seat_ids = conn.execute(
            select(Seat.id)
            .outerjoin(Order, Order.seat_id == Seat.id)
            .where(Seat.event_id == 1, Order.id.is_(None))
            .order_by(Seat.id)
            .limit(seats_count)
        ).scalars().all()
    if len(seat_ids) < seats_count:  # pragma: no cover
        print("Not enough unreserved seats for scenario 2.")
        return False

    def job(args):
        seat_id, i = args
        return seat_id, _reserve(seat_id, f"multi{i}")

    jobs = [(sid, i) for sid in seat_ids for i in range(per_seat)]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        results = list(pool.map(job, jobs))

    per_seat_status: dict[int, list[int]] = {}
    for seat_id, status in results:
        per_seat_status.setdefault(seat_id, []).append(status)

    ok = True
    for seat_id in seat_ids:
        statuses = per_seat_status[seat_id]
        s201 = statuses.count(201)
        s409 = statuses.count(409)
        orders = _orders_for_seat(engine, seat_id)
        line = f"  seat {seat_id}: 201={s201} 409={s409} orders_in_db={orders}"
        if not (s201 == 1 and s409 == per_seat - 1 and orders == 1):
            ok = False
            line += "  <-- FAIL"
        print(line)
    print("RESULT:", "PASS" if ok else "FAIL")
    return ok


def main() -> int:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    results = [
        scenario_one_seat(engine),
        scenario_multi_seat(engine),
    ]
    print("\nOVERALL:", "PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
