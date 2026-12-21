# Database Relationship Diagram

## Overview

The Ticket Sales API uses four normalized tables with foreign key relationships:

```mermaid
erDiagram
    EVENTS ||--o{ SEATS : "has many seats"
    SEATS ||--|| ORDERS : "at most one order"
    CUSTOMERS ||--o{ ORDERS : "can have many orders"
    ORDERS ||--|| SEATS : "references one seat"
    ORDERS ||--|| CUSTOMERS : "references one customer"

    EVENTS {
        int id PK "surrogate primary key"
        string name "event name"
        string location "venue"
        datetime event_date "when it happens"
        datetime created_at "row creation time"
    }

    CUSTOMERS {
        int id PK "surrogate primary key"
        string full_name "customer name"
        string email UK "unique email address"
        datetime created_at "row creation time"
    }

    SEATS {
        int id PK "surrogate primary key"
        int event_id FK "references events.id"
        string seat_number "e.g. A1, B12"
        datetime created_at "row creation time"
    }

    ORDERS {
        int id PK "surrogate primary key"
        int seat_id FK UK "references seats.id, unique"
        int customer_id FK "references customers.id"
        datetime created_at "row creation time"
    }
```

## Tables

### events

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | integer | PK | Surrogate primary key |
| name | varchar(200) | NOT NULL | Event name |
| location | varchar(200) | NOT NULL | Venue / location |
| event_date | timestamptz | NOT NULL | When the event occurs |
| created_at | timestamptz | NOT NULL, server default now() | Row creation timestamp |

### customers

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | integer | PK | Surrogate primary key |
| full_name | varchar(200) | NOT NULL | Customer's full name |
| email | varchar(320) | NOT NULL, UNIQUE | Unique email address |
| created_at | timestamptz | NOT NULL, server default now() | Row creation timestamp |

### seats

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | integer | PK | Surrogate primary key |
| event_id | integer | FK → events.id, NOT NULL | Which event this seat belongs to |
| seat_number | varchar(50) | NOT NULL | Seat label (e.g. "A1") |
| created_at | timestamptz | NOT NULL, server default now() | Row creation timestamp |

**Unique constraint:** `(event_id, seat_number)` — the same seat number can exist in different events, but not twice within the same event.

### orders

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | integer | PK | Surrogate primary key |
| seat_id | integer | FK → seats.id, NOT NULL, UNIQUE | The reserved seat (unique = at most one order per seat) |
| customer_id | integer | FK → customers.id, NOT NULL | Who made the reservation |
| created_at | timestamptz | NOT NULL, server default now() | When the reservation was made |

**Unique constraint:** `seat_id` — this is the database-level guarantee that a seat can never be double-booked.

## Relationships

- **One event has many seats** — `seats.event_id` references `events.id` with `ON DELETE CASCADE` (deleting an event removes its seats).
- **One customer can have many orders** — `orders.customer_id` references `customers.id` with `ON DELETE RESTRICT` (a customer's purchase history is never silently deleted).
- **One seat can have at most one active reservation** — `orders.seat_id` is UNIQUE, enforced by the database.
- **Each order references one seat and one customer** — both foreign keys are NOT NULL.

## Indexes

| Table | Index | Purpose |
|-------|-------|---------|
| seats | `(event_id)` | Fast lookup of seats by event (critical for the available-seats query) |
| seats | `(event_id, seat_number)` unique | Prevents duplicate seat numbers within an event |
| orders | `(seat_id)` unique | Prevents double reservations (the core concurrency guard) |
| orders | `(customer_id)` | Fast lookup of a customer's orders |
| customers | `(email)` unique | Prevents duplicate customer emails |

## Delete Behaviour

| Relationship | On Delete | Rationale |
|--------------|-----------|-----------|
| events → seats | CASCADE | If an event is deleted, its seats have no meaning without it. |
| seats → orders | CASCADE | If a seat is removed, its reservation record is removed too. |
| customers → orders | RESTRICT | A customer's purchase history must be preserved; delete the customer only after handling their orders. |

## Why This Shape

1. **Surrogate keys** (`id` on every table) — stable, meaningless identifiers that never change, unlike names or seat numbers which could be edited.
2. **Foreign keys** — the database itself enforces referential integrity; you cannot order a seat that doesn't exist or for a customer that doesn't exist.
3. **Normalisation** — customer details (name, email) are stored once in `customers`, not repeated in every `orders` row. Seat numbers are stored once in `seats`, not repeated in `orders`.
4. **No repeated groups** — instead of columns like `seat1`, `seat2`, `seat3` on an event, each seat is its own row in `seats`. This scales to any number of seats.
5. **Unique constraint on `orders.seat_id`** — this is the final guarantee against double booking, enforced by PostgreSQL even under concurrent access.
