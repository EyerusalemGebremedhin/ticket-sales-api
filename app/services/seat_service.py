from sqlalchemy.orm import Session

from app.models.seat import Seat
from app.repositories.order_repository import get_order_for_seat
from app.schemas.seat import OrderInSeat, SeatDetail


def get_seat_detail(db: Session, seat_id: int) -> SeatDetail | None:
    """Return a seat with its reservation (if any) in a single logical lookup.

    Reservations are read after the seat; this is one seat at a time (not a list
    endpoint) so the extra customer query is not an N+1 problem.
    """
    seat = db.get(Seat, seat_id)
    if seat is None:
        return None

    order = get_order_for_seat(db, seat_id)
    if order is None:
        return SeatDetail(
            id=seat.id, event_id=seat.event_id, seat_number=seat.seat_number,
            reserved=False, order=None,
        )

    customer = order.customer
    order_info = OrderInSeat(
        order_id=order.id,
        customer_name=customer.full_name,
        customer_email=customer.email,
        created_at=order.created_at,
    )
    return SeatDetail(
        id=seat.id, event_id=seat.event_id, seat_number=seat.seat_number,
        reserved=True, order=order_info,
    )
