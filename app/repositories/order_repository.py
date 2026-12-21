from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order


def insert_order(db: Session, seat_id: int, customer_id: int) -> Order:
    """Add an order and flush it so the UNIQUE(seat_id) constraint is enforced.

    Raises sqlalchemy.exc.IntegrityError if the seat already has an order; the
    caller converts that into an HTTP 409.
    """
    order = Order(seat_id=seat_id, customer_id=customer_id)
    db.add(order)
    db.flush()
    return order


def count_orders_for_seat(db: Session, seat_id: int) -> int:
    return len(db.execute(select(Order.id).where(Order.seat_id == seat_id)).scalars().all())


def get_order_for_seat(db: Session, seat_id: int) -> Order | None:
    return db.execute(select(Order).where(Order.seat_id == seat_id)).scalar_one_or_none()
