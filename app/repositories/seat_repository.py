from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models.seat import Seat
from app.models.order import Order


def get_available_seats(
    db: Session, event_id: int, limit: int = 100, offset: int = 0
) -> tuple[list[Seat], int]:
    """Return unreserved seats for an event, using NOT EXISTS to exclude orders.

    A single SQL query (no N+1). Performance relies on:
      - index on seats(event_id)
      - unique index on orders(seat_id)
    """
    base = select(Seat).where(Seat.event_id == event_id).where(
        ~select(Order.seat_id).where(Order.seat_id == Seat.id).exists()
    )

    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()

    rows = (
        db.execute(
            base.order_by(Seat.seat_number.asc()).limit(limit).offset(offset)
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)
