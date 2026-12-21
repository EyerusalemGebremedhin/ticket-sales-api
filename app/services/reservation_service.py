from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.seat import Seat
from app.models.order import Order
from app.repositories.customer_repository import get_or_create
from app.repositories.order_repository import insert_order

logger = get_logger(__name__)


class ReservationResult:
    def __init__(
        self,
        ok: bool,
        order: Order | None,
        message: str,
        status_code: int,
        customer=None,
    ):
        self.ok = ok
        self.order = order
        self.message = message
        self.status_code = status_code
        self.customer = customer


def reserve_seat(
    db: Session, seat_id: int, customer_name: str, customer_email: str
) -> ReservationResult:
    """Reserve a seat safely under concurrency.

    Safety layers (in order):
      1. Lock the target seat row with SELECT ... FOR UPDATE so concurrent
         requests for the same seat are serialized inside this transaction.
      2. Get-or-create the customer (email is unique).
      3. Insert the order. The UNIQUE constraint on orders.seat_id is the final
         guarantee: if a concurrent transaction already reserved the seat, the
         insert raises IntegrityError and we return HTTP 409 (never a double
         booking, never an unhandled 500).

    Only one transaction can commit an order for a given seat.
    """
    # 1. Validate the seat exists and lock it for this transaction.
    seat = db.execute(
        select(Seat).where(Seat.id == seat_id).with_for_update()
    ).scalar_one_or_none()
    if seat is None:
        logger.info("reserve seat_id=%s result=not_found", seat_id)
        return ReservationResult(False, None, "Seat not found", 404)

    customer_email = customer_email.strip().lower()
    if not customer_name or not customer_name.strip():
        logger.info("reserve seat_id=%s result=invalid_customer", seat_id)
        return ReservationResult(False, None, "customer_name is required", 400)
    if not customer_email:
        logger.info("reserve seat_id=%s result=invalid_email", seat_id)
        return ReservationResult(False, None, "customer_email is required", 400)

    # 2. Resolve (or create) the customer.
    customer = get_or_create(db, customer_name.strip(), customer_email)

    # 3. Insert the order; the UNIQUE(seat_id) constraint is the final guard.
    try:
        order = insert_order(db, seat_id, customer.id)
    except IntegrityError:
        # A concurrent transaction already reserved this seat.
        db.rollback()
        logger.warning("reserve seat_id=%s result=conflict", seat_id)
        return ReservationResult(False, None, "Seat already reserved", 409)

    db.commit()
    db.refresh(order)
    logger.info(
        "reserve seat_id=%s result=reserved order_id=%s customer_id=%s",
        seat_id,
        order.id,
        customer.id,
    )
    return ReservationResult(
        True,
        order,
        "Seat reserved successfully",
        201,
        customer=customer,
    )
