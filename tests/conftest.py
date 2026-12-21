"""Shared pytest fixtures.

Uses a dedicated test database (ticket_sales_test) and the real PostgreSQL
engine for concurrency tests. API-level tests use FastAPI's TestClient with a
dependency override; the concurrency test starts a real uvicorn server so the
requests truly run concurrently with separate database connections.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request

import pytest
from sqlalchemy import create_engine, select, text

# Ensure the project root is importable.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales_test",
)

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.event import Event  # noqa: E402
from app.models.order import Order  # noqa: E402
from app.models.seat import Seat  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    Base.metadata.drop_all(bind=eng)
    Base.metadata.create_all(bind=eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def clean_db(engine):
    """Truncate all tables between tests so each test starts empty."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE orders, seats, customers, events "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture()
def client(engine, clean_db):
    """TestClient with get_db overridden to the test engine."""
    from sqlalchemy.orm import sessionmaker

    TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def seed_event_with_seats(engine, event_name: str, num_seats: int, reserved: int = 0):
    """Create one event with num_seats seats and optionally reserve the first `reserved`."""
    from datetime import datetime, timedelta, timezone
    from sqlalchemy.orm import Session

    with Session(engine) as session:
        event = Event(
            name=event_name,
            location="Test Location",
            event_date=datetime.now(timezone.utc) + timedelta(days=30),
        )
        session.add(event)
        session.flush()
        event_id = event.id
        for i in range(1, num_seats + 1):
            session.add(Seat(event_id=event_id, seat_number=f"A{i}"))
        session.flush()
        if reserved > 0:
            customer = Customer(full_name="Seed Customer", email="seed@example.com")
            session.add(customer)
            session.flush()
            for i in range(1, reserved + 1):
                seat_id = session.execute(
                    select(Seat.id).where(
                        Seat.event_id == event_id, Seat.seat_number == f"A{i}"
                    )
                ).scalar_one()
                session.add(Order(seat_id=seat_id, customer_id=customer.id))
        session.commit()
    return event_id


@pytest.fixture()
def seeded_small(engine, clean_db):
    """One event with 50 seats, 3 reserved."""
    seed_event_with_seats(engine, "Test Event", 50, reserved=3)
    return engine


# --- Live uvicorn server for true concurrent HTTP requests ---

LIVE_PORT = int(os.getenv("LIVE_TEST_PORT", "8011"))


@pytest.fixture(scope="session")
def live_server_url():
    """Start a real uvicorn server against the test DB and yield its base URL."""
    env = os.environ.copy()
    env["DATABASE_URL"] = TEST_DATABASE_URL
    env["PYTHONPATH"] = ROOT
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "127.0.0.1", "--port", str(LIVE_PORT),
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{LIVE_PORT}"
    # Wait for the server to become ready.
    for _ in range(100):
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    else:  # pragma: no cover
        proc.terminate()
        raise RuntimeError("Live test server failed to start")

    # Ensure a clean, known dataset for the concurrency test.
    with create_engine(TEST_DATABASE_URL).begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE orders, seats, customers, events "
                "RESTART IDENTITY CASCADE"
            )
        )
    seed_event_with_seats(create_engine(TEST_DATABASE_URL), "Live Event", 100, reserved=0)

    yield url

    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:  # pragma: no cover
        proc.kill()
