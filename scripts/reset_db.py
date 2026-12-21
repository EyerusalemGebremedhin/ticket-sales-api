"""Reset the development database and re-seed it.

Truncates orders, seats, customers and events (with CASCADE) then runs the seed
script. Safe to run repeatedly.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text  # noqa: E402

import seed  # noqa: E402  (same directory)


def reset_and_seed() -> None:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL environment variable is required")

    engine = create_engine(database_url, pool_pre_ping=True)

    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE orders, seats, customers, events "
                "RESTART IDENTITY CASCADE"
            )
        )
        conn.commit()

    print("Database reset complete (orders, seats, customers, events truncated).")
    seed.seed()


if __name__ == "__main__":
    reset_and_seed()
