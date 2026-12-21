from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.order import ReservationRequest, ReservationResponse
from app.services.reservation_service import reserve_seat

router = APIRouter(prefix="/seats", tags=["reservations"])


@router.post(
    "/{seat_id}/reserve",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def reserve_seat_endpoint(
    seat_id: int,
    request: ReservationRequest,
    db: Session = Depends(get_db),
):
    result = reserve_seat(db, seat_id, request.customer_name, request.customer_email)
    if result.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status_code=404, detail=result.message)
    if result.status_code == status.HTTP_400_BAD_REQUEST:
        raise HTTPException(status_code=400, detail=result.message)
    if result.status_code == status.HTTP_409_CONFLICT:
        raise HTTPException(status_code=409, detail=result.message)

    order = result.order
    customer = result.customer
    return ReservationResponse(
        ok=True,
        order_id=order.id,
        seat_id=order.seat_id,
        customer_id=customer.id,
        customer_name=customer.full_name,
        customer_email=customer.email,
        message=result.message,
    )
