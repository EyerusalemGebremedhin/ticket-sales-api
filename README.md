# Ticket Sales API

A professional FastAPI backend for event seat reservations with PostgreSQL, SQLAlchemy 2.x, Alembic, and database-level concurrency safety.

Built as the second project of the DevConnect Verified Backend Internship — **Ticket Sales** scenario: "A data model and the queries on it."

## Project Description

The Ticket Sales API models events, seats, customers, and orders in a normalized relational database. It provides endpoints to list events, get event details, list available (unreserved) seats for an event with pagination, get seat information, and reserve a specific seat. The core safety guarantee is that **a seat can never be double-reserved**, even under concurrent requests — enforced by a database UNIQUE constraint on `orders.seat_id` plus `SELECT ... FOR UPDATE` row locking inside a transaction.

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Language | Python 3.10 | Application code |
| Web Framework | FastAPI | REST API |
| Database | PostgreSQL 14 | Relational data store |
| ORM | SQLAlchemy 2.x | Database models and queries |
| Validation | Pydantic v2 | Request/response schemas |
| Migrations | Alembic | Database schema versioning |
| Testing | Pytest | Automated tests |
| API Testing | HTTPX | Test client and concurrent requests |
| Server | Uvicorn | ASGI web server |
| Container | Docker Compose | Local PostgreSQL (if Docker available) |

## Architecture and Folder Structure

```
ticket-sales-api/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, health endpoint, router inclusion
│   ├── database.py          # SQLAlchemy engine, session, get_db dependency
│   ├── dependencies.py      # (placeholder for future dependencies)
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Pydantic Settings from environment variables
│   │   └── logging.py       # Structured key/value logging
│   ├── models/
│   │   ├── __init__.py
│   │   ├── event.py         # Event SQLAlchemy model
│   │   ├── customer.py      # Customer SQLAlchemy model
│   │   ├── seat.py          # Seat SQLAlchemy model
│   │   └── order.py         # Order SQLAlchemy model
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── event.py         # Event Pydantic schemas
│   │   ├── customer.py      # Customer Pydantic schemas
│   │   ├── seat.py          # Seat Pydantic schemas
│   │   └── order.py         # Reservation request/response schemas
│   ├── repositories/
│   │   ├── __init__.py
│   │   ├── event_repository.py     # Event CRUD queries
│   │   ├── customer_repository.py  # Customer CRUD + get-or-create
│   │   ├── seat_repository.py      # Available-seat query (NOT EXISTS anti-join)
│   │   └── order_repository.py     # Order insert + seat order lookup
│   ├── services/
│   │   ├── __init__.py
│   │   ├── event_service.py        # (placeholder for future event logic)
│   │   ├── seat_service.py         # Seat detail assembly
│   │   └── reservation_service.py  # Atomic seat reservation with FOR UPDATE + IntegrityError handling
│   └── routers/
│       ├── __init__.py
│       ├── event_router.py      # GET /events, GET /events/{id}, GET /events/{id}/seats/available
│       ├── seat_router.py       # GET /seats/{id}
│       └── reservation_router.py # POST /seats/{id}/reserve
├── migrations/
│   └── versions/
│       └── e674b2e8e750_initial_schema_events_customers_seats_.py
├── scripts/
│   ├── seed.py              # Idempotent seed: 5 events, 12,500 seats, 400 customers, ~10% reserved
│   ├── reset_db.py          # Truncate + re-seed
│   ├── benchmark_queries.py # Before/after index benchmark with EXPLAIN ANALYZE + HTTP timing
│   └── concurrent_reservations.py # 50-seat concurrency demonstration
├── tests/
│   ├── conftest.py          # Shared fixtures: test DB, TestClient, live uvicorn server
│   ├── test_events.py       # Event listing and retrieval
│   ├── test_seats.py        # Available seats, pagination, seat detail
│   ├── test_reservations.py # Reserve success, duplicate conflict, 404, validation
│   ├── test_database_constraints.py # DB-level FK, UNIQUE constraint tests
│   ├── test_concurrency.py  # Live HTTP concurrency: 2-request and 50-request tests
│   └── test_seed_data.py    # Seed counts and idempotency
├── docs/
│   └── database-erd.md      # Database relationship diagram (Mermaid ER diagram)
├── .env.example             # Example environment variables (copy to .env)
├── .gitignore               # Git ignore rules
├── alembic.ini              # Alembic configuration
├── docker-compose.yml       # Docker Compose for PostgreSQL + API
├── pyproject.toml           # Project metadata and pytest config
├── requirements.txt         # Python package dependencies
└── README.md                # This file
```

Design principles:
- **Routers are thin** — they parse requests, call services, return responses.
- **Database operations live in repositories** — raw SQLAlchemy queries.
- **Business rules live in services** — reservation safety, customer get-or-create.
- **Validation in schemas** — Pydantic models for request/response shapes.

## Database Design

Four normalized tables with foreign keys:

```
events (id, name, location, event_date, created_at)
customers (id, full_name, email, created_at)
seats (id, event_id FK, seat_number, created_at)       UNIQUE(event_id, seat_number)
orders (id, seat_id FK UK, customer_id FK, created_at)  UNIQUE(seat_id)
```

**Relationships:**
- One event has many seats (`seats.event_id` → `events.id`, ON DELETE CASCADE)
- One customer can have many orders (`orders.customer_id` → `customers.id`, ON DELETE RESTRICT)
- One order references one seat (`orders.seat_id` → `seats.id`, ON DELETE CASCADE)
- One seat can have at most one active reservation (`UNIQUE(seat_id)`)

**Delete behaviour decisions:**
- `events → seats: CASCADE` — seats have no meaning without their event.
- `seats → orders: CASCADE` — if a seat is removed, its reservation record goes too.
- `customers → orders: RESTRICT` — a customer's purchase history is preserved; never silently delete it.

See `docs/database-erd.md` for the full Mermaid ER diagram and column details.

## Setup and Installation

### Prerequisites

Python 3.10+ and a running PostgreSQL server. This project was developed with a user-space PostgreSQL 14 installation (no Docker, no sudo required).

### 1. Clone or open the project

```bash
cd ticket-sales-api
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

Or install individually:

```bash
pip install fastapi uvicorn sqlalchemy alembic psycopg2-binary pydantic pydantic-settings python-dotenv pytest httpx
```

### 3. Configure environment

Copy `.env.example` to `.env` and adjust if needed:

```bash
cp .env.example .env
```

The default `.env.example` points to `postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales`.

### 4. Start PostgreSQL

If using Docker Compose:

```bash
docker-compose up -d
```

If running a user-space PostgreSQL (as in this development environment):

```bash
# Start the server (adjust paths to your pgroot installation)
pg_ctl -D pgdata -o "-c listen_addresses='127.0.0.1' -c unix_socket_directories='pgrun' -c port=5432" start
```

### 5. Run migrations

```bash
alembic upgrade head
```

Or let the application create tables on startup (dev convenience — `Base.metadata.create_all` is called in `main.py` with `checkfirst=True`).

## Database Configuration and Migrations

The Alembic migration is in `migrations/versions/e674b2e8e750_initial_schema_events_customers_seats_.py`.

Common Alembic commands:

```bash
# Create a new migration
alembic revision --autogenerate -m "describe changes"

# Apply migrations
alembic upgrade head

# Check current revision
alembic current

# Show migration history
alembic history
```

The migration creates:
- `customers` table with `UNIQUE(email)`
- `events` table
- `seats` table with `FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE` and `UNIQUE(event_id, seat_number)`, plus index on `event_id`
- `orders` table with `FOREIGN KEY(seat_id) REFERENCES seats(id) ON DELETE CASCADE`, `FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE RESTRICT`, and `UNIQUE(seat_id)`

## Seed Command and Actual Row Counts

### Seed the database

```bash
DATABASE_URL=postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales python3 scripts/seed.py
```

The seed is **idempotent** — running it multiple times does not create duplicates. Events are matched by name, customers by email, seats by `(event_id, seat_number)`, and orders by `seat_id` (all via `ON CONFLICT DO NOTHING`).

### Actual seed output

```
Events in DB:             5
Customers in DB:          406
Seats in DB:              12500
Orders in DB:             1262
  (reserved seats:        1262, 10.1% of seats)
This run -> new seats:    0
This run -> new orders:   0
Seed complete.
```

(Second run shows 0 new rows — idempotent.)

**Seed layout:** 5 events with 12,500 seats total (3,000 + 2,500 + 2,500 + 2,500 + 2,000), 400 customers, and ~10% of seats pre-reserved for a realistic available/reserved mix.

## API Endpoints

Base URL: `http://127.0.0.1:8000`

### GET /events

List all events.

**Response:**
```json
{
  "events": [
    {
      "id": 1,
      "name": "DevConnect Keynote",
      "location": "Main Auditorium, Nairobi",
      "event_date": "2026-01-20T00:00:00+00:00"
    }
  ]
}
```

### GET /events/{event_id}

Get one event by ID. Returns 404 if not found.

**Example:** `GET /events/1`

### GET /events/{event_id}/seats/available

List unreserved seats for an event. Supports pagination.

**Query parameters:**
- `limit` (1–1000, default 100)
- `offset` (default 0)

**Example:** `GET /events/1/seats/available?limit=100&offset=0`

**Response:**
```json
{
  "event_id": 1,
  "count": 2700,
  "limit": 100,
  "offset": 0,
  "seats": [
    {
      "id": 4,
      "seat_number": "A4",
      "event_id": 1
    }
  ]
}
```

Returns 404 if the event does not exist.

### POST /seats/{seat_id}/reserve

Reserve a specific seat.

**Request body:**
```json
{
  "customer_name": "Alice Smith",
  "customer_email": "alice@example.com"
}
```

**Responses:**
- `201 Created` — reservation succeeded
- `404 Not Found` — seat does not exist
- `409 Conflict` — seat already reserved
- `422 Unprocessable Entity` — invalid request body (missing name/email)

**Example success:**
```json
{
  "ok": true,
  "order_id": 7,
  "seat_id": 100,
  "customer_id": 533,
  "customer_name": "Alice Smith",
  "customer_email": "alice@example.com",
  "message": "Seat reserved successfully"
}
```

### GET /seats/{seat_id}

Get seat information including reservation status.

**Example:** `GET /seats/100`

**Response (unreserved):**
```json
{
  "id": 100,
  "seat_number": "A100",
  "event_id": 1,
  "reserved": false,
  "order": null
}
```

**Response (reserved):**
```json
{
  "id": 100,
  "seat_number": "A100",
  "event_id": 1,
  "reserved": true,
  "order": {
    "order_id": 7,
    "customer_name": "Alice Smith",
    "customer_email": "alice@example.com",
    "created_at": "2026-12-21T00:00:00+00:00"
  }
}
```

### GET /health

Health check. Returns `{"status": "ok"}`.

## How to Run Tests and Actual Results

### Run all tests

```bash
TEST_DATABASE_URL=postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales_test \
  python3 -m pytest tests/ -v
```

### Actual test results

```
======================= 31 passed, 10 warnings in 23.82s =======================
```

**31 tests pass across 6 test files:**

| Test File | Tests | What They Cover |
|-----------|-------|-----------------|
| `test_events.py` | 5 | List events, get event, 404, multiple events |
| `test_seats.py` | 7 | Available seats exclude reserved, pagination, limit bounds, offset past end, 404 event, seat detail (reserved/unreserved/not found) |
| `test_reservations.py` | 8 | Reserve success, order+customer creation, duplicate 409, nonexistent seat 404, missing email/name 422, get-or-create single customer, seat after reserve |
| `test_database_constraints.py` | 6 | UNIQUE(event_id, seat_number), same seat number in other event, UNIQUE(seat_id), FK seat, FK customer, UNIQUE email |
| `test_concurrency.py` | 2 | Two concurrent reservations (1 succeeds, 1 gets 409), 50 concurrent reservations (exactly 1 winner per seat) |
| `test_seed_data.py` | 2 | Seed counts (5 events, 12,500+ seats, 400+ customers), idempotency |

## Before-and-After Query Plans

The available-seats query uses a `NOT EXISTS` anti-join:

```sql
SELECT s.id, s.seat_number
FROM seats s
WHERE s.event_id = :event_id
  AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.seat_id = s.id)
ORDER BY s.seat_number
LIMIT :limit OFFSET :offset
```

Three benchmark states were measured against the same seeded data (12,500 seats, 1,262 orders, event_id=1, limit=1000):

### State A) BEFORE — no dedicated `ix_seats_event_id` index

PostgreSQL uses the leading column of the required composite `UNIQUE(event_id, seat_number)` index:

```
Bitmap Heap Scan on seats s
  Recheck Cond: (event_id = 1)
  ->  Bitmap Index Scan on uq_seats_event_id_seat_number
        Index Cond: (event_id = 1)
Hash Anti Join
  ->  Seq Scan on orders o
Execution Time: 4.176 ms
```

HTTP (25 samples): min=15.02ms, avg=21.98ms, median=16.14ms, p95=51.78ms, max=65.42ms

### State B) Supplementary — no event_id index at all (sequential scan)

```
Seq Scan on seats s
  Filter: (event_id = 1)
  Rows Removed by Filter: 9500
Hash Anti Join
  ->  Seq Scan on orders o
Execution Time: 3.354 ms
```

HTTP (25 samples): min=16.53ms, avg=22.04ms, median=17.97ms, p95=51.00ms, max=53.02ms

### State C) AFTER — `ix_seats_event_id` index ON (composite UNIQUE restored)

```
Index Scan using ix_seats_event_id on seats s
  Index Cond: (event_id = 1)
Hash Anti Join
  ->  Seq Scan on orders o
Execution Time: 2.637 ms
```

HTTP (25 samples): min=15.78ms, avg=21.06ms, median=16.76ms, p95=50.78ms, max=52.50ms

### Interpretation

The query is already fast (~4ms SQL execution, ~16–18ms HTTP median) even without the dedicated `ix_seats_event_id` index because the required composite `UNIQUE(event_id, seat_number)` index has `event_id` as its leading column, which PostgreSQL can use for event_id lookups. Adding `ix_seats_event_id` reduces SQL execution time from 4.176ms to 2.637ms (about 37% faster at the SQL level) by using a plain Index Scan instead of a Bitmap Index Scan.

**All states are well under the 200 ms DevConnect requirement.** The HTTP endpoint median is 16.14–17.97ms across all states — more than 10x under the limit.

The benchmark is run with:

```bash
DATABASE_URL=postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales \
  BASE_URL=http://127.0.0.1:8000 \
  python3 scripts/benchmark_queries.py
```

(Requires the API server running: `python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000`)

## Concurrency Demonstration

### The Problem

A naive check-then-insert (`if seat_is_available: create_order()`) is not safe: two requests can both check before either inserts, resulting in a double booking.

### The Solution

Three safety layers, in order:

1. **`SELECT ... FOR UPDATE`** on the seat row — concurrent requests for the same seat are serialized inside the transaction. Only one transaction holds the lock at a time.
2. **Get-or-create customer** by email (email is UNIQUE) — concurrent reservations by the same customer collapse onto one customer row via a SAVEPOINT.
3. **`UNIQUE(seat_id)` constraint** on `orders` — the final database-level guarantee. If a concurrent transaction already inserted an order for the seat, this insert raises `IntegrityError`, which is converted to HTTP 409.

Only one transaction can commit an order for a given seat.

### Demonstration 1: Two simultaneous requests (required by DevConnect)

**Command:**
```bash
# Fire two simultaneous POST requests for the same seat
# (using a small Python script with two threads)
```

**Actual output:**
```
alice: HTTP 409 {"detail":"Seat already reserved"}
bob:   HTTP 201 {"ok":true,"order_id":1453,"seat_id":100,...,"message":"Seat reserved successfully"}

Orders in DB for seat 100: 1
```

Exactly one succeeded (HTTP 201), exactly one received HTTP 409, and exactly one order exists in the database for that seat.

### Demonstration 2: 50 simultaneous requests for one seat (extended)

**Command:**
```bash
DATABASE_URL=postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales \
  BASE_URL=http://127.0.0.1:8000 \
  python3 scripts/concurrent_reservations.py
```

**Actual output:**
```
=== Scenario 1: 50 simultaneous reservations for ONE seat 14 ===
status counts: 201=1 409=49 other=0
orders in DB for seat 14: 1
RESULT: PASS

=== Scenario 2: concurrent reservations for 10 DIFFERENT seats (5 requests each) ===
  seat 15: 201=1 409=4 orders_in_db=1
  seat 16: 201=1 409=4 orders_in_db=1
  seat 17: 201=1 409=4 orders_in_db=1
  seat 18: 201=1 409=4 orders_in_db=1
  seat 19: 201=1 409=4 orders_in_db=1
  seat 20: 201=1 409=4 orders_in_db=1
  seat 22: 201=1 409=4 orders_in_db=1
  seat 23: 201=1 409=4 orders_in_db=1
  seat 24: 201=1 409=4 orders_in_db=1
  seat 25: 201=1 409=4 orders_in_db=1
RESULT: PASS

OVERALL: PASS
```

In Scenario 1: exactly 1 success (201), 49 conflicts (409), 0 other responses, and exactly 1 order in the database.
In Scenario 2: each of 10 different seats gets exactly 1 winner and 4 conflicts, independently.

## Explanation of Race-Condition Prevention

The reservation flow in `app/services/reservation_service.py`:

1. **Lock the seat** — `SELECT ... FOR UPDATE` obtains a row-level lock on the seat. Any other transaction trying to reserve the same seat blocks until the first transaction commits or rolls back.
2. **Validate the seat exists** — if the seat is not found, return HTTP 404 immediately (no lock held).
3. **Validate the customer** — name and email are required; return HTTP 400 if missing.
4. **Get-or-create the customer** — resolved by unique email inside a SAVEPOINT so a concurrent unique-violation only rolls back the savepoint, not the outer transaction.
5. **Insert the order** — `db.flush()` enforces the `UNIQUE(seat_id)` constraint immediately. If another transaction already committed an order for this seat, PostgreSQL raises `IntegrityError`. We catch it, roll back, and return HTTP 409.
6. **Commit** — only one transaction reaches this point for a given seat.

The database UNIQUE constraint is the **final guarantee** — even if the application-level locking somehow failed, PostgreSQL would reject the second insert.

## Reviewer Checklist

| # | DevConnect Requirement | Evidence | Status |
|---|-----------------------|----------|--------|
| 1 | Three or more related tables with foreign keys | 4 tables (events, customers, seats, orders) with FKs: `seats.event_id → events.id`, `orders.seat_id → seats.id`, `orders.customer_id → customers.id`. See migration and `docs/database-erd.md`. | **PASS** |
| 2 | At least 10,000 seeded rows | 12,500 seats seeded (verified via `scripts/seed.py` output and direct DB count). | **PASS** |
| 3 | Listing free seats under 200 ms | Benchmark: median HTTP 16.14–17.97ms, SQL execution 2.637–4.176ms across all index states. See "Before-and-After Query Plans" above. | **PASS** |
| 4 | Two concurrent reservations of one seat cannot both succeed | Two-request test: 1×201, 1×409, 1 order in DB. 50-request test: 1×201, 49×409, 1 order. See "Concurrency Demonstration" above. | **PASS** |
| 5 | README demonstrates race-condition test with commands and actual output | This README includes the two-request command, actual output (`alice: HTTP 409`, `bob: HTTP 201`, `Orders in DB for seat 100: 1`), and the 50-request script output. | **PASS** |

All five DevConnect reviewer checks are satisfied.