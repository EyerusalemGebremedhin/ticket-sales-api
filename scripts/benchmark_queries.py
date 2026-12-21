"""Benchmark the available-seats endpoint before/after the index on seats(event_id).

States (same dataset, same query parameters, same conditions):
  A) BEFORE : ix_seats_event_id OFF; the required UNIQUE(uq_seats_event_id_seat_number)
              index still exists and (leading event_id) the planner uses it.
  B) no idx : ix_seats_event_id OFF and the composite unique constraint dropped
              -> a true sequential scan (proves an event_id index matters).
  C) AFTER  : ix_seats_event_id ON; required composite unique restored.

For each state we capture EXPLAIN ANALYZE (SQL) and a full HTTP benchmark of
GET /events/{id}/seats/available?limit=1000 (min/avg/median/p95/max ms).

The required composite UNIQUE constraint and ix_seats_event_id are restored at
the end. The composite constraint is only dropped in state B for measurement.
"""

from __future__ import annotations

import os
import statistics
import sys
import time

import httpx
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales"
)
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
INDEX_NAME = "ix_seats_event_id"
UQ_CONSTRAINT = "uq_seats_event_id_seat_number"
LIMIT = 1000
SAMPLES = 25

AVAILABLE_SQL = """
SELECT s.id, s.seat_number
FROM seats s
WHERE s.event_id = :event_id
  AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.seat_id = s.id)
ORDER BY s.seat_number
LIMIT :limit OFFSET :offset
"""


def run_sql(engine, sql, params=None):
    with engine.begin() as conn:
        conn.execute(text(sql), params or {})
        conn.execute(text("ANALYZE seats"))
        conn.execute(text("ANALYZE orders"))


def plan(engine, event_id, limit=LIMIT):
    with engine.connect() as conn:
        res = conn.execute(
            text(f"EXPLAIN (ANALYZE, BUFFERS) {AVAILABLE_SQL}"),
            {"event_id": event_id, "limit": limit, "offset": 0},
        )
        return "\n".join(r[0] for r in res)


def http_stats(event_id, limit=LIMIT, samples=SAMPLES):
    times = []
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        url = f"{BASE_URL}/events/{event_id}/seats/available"
        for _ in range(samples):
            start = time.perf_counter()
            r = client.get(url, params={"limit": limit, "offset": 0})
            times.append((time.perf_counter() - start) * 1000)
            assert r.status_code == 200, r.text
    times.sort()
    return {
        "min": times[0],
        "avg": statistics.mean(times),
        "median": statistics.median(times),
        "p95": times[max(0, int(round(0.95 * (len(times) - 1))))],
        "max": times[-1],
    }


def section(event_id, name, p, st):
    print(f"\n########## {name} ##########")
    print("--- EXPLAIN ANALYZE (SQL execution, LIMIT %d) ---" % LIMIT)
    print(p)
    print(f"--- HTTP GET /events/{event_id}/seats/available?limit={LIMIT} "
          f"({SAMPLES} samples, full response) ---")
    print(f"min={st['min']:.2f}ms avg={st['avg']:.2f}ms median={st['median']:.2f}ms "
          f"p95={st['p95']:.2f}ms max={st['max']:.2f}ms")


def main():
    event_id = int(os.getenv("EVENT_ID", "1"))
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    run_sql(engine, f"DROP INDEX IF EXISTS {INDEX_NAME}")
    section(event_id, "A) BEFORE: no ix_seats_event_id (planner uses required composite UNIQUE index)",
            plan(engine, event_id), http_stats(event_id))

    run_sql(engine, f"ALTER TABLE seats DROP CONSTRAINT IF EXISTS {UQ_CONSTRAINT}")
    section(event_id, "B) Supplementary: no event_id index at all (sequential scan)",
            plan(engine, event_id), http_stats(event_id))

    run_sql(engine, f"CREATE INDEX IF NOT EXISTS {INDEX_NAME} ON seats(event_id)")
    run_sql(engine, f"ALTER TABLE seats ADD CONSTRAINT {UQ_CONSTRAINT} "
                   f"UNIQUE (event_id, seat_number)")
    section(event_id, "C) AFTER: ix_seats_event_id ON (+ required composite UNIQUE restored)",
            plan(engine, event_id), http_stats(event_id))

    print("\nRestored: ix_seats_event_id ON and composite UNIQUE constraint present.")


if __name__ == "__main__":
    main()
