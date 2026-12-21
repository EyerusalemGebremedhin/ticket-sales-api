from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.seat import SeatDetail
from app.services.seat_service import get_seat_detail

router = APIRouter(prefix="/seats", tags=["seats"])


@router.get("/{seat_id}", response_model=SeatDetail)
def get_seat(seat_id: int, db: Session = Depends(get_db)):
    detail = get_seat_detail(db, seat_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seat not found")
    return detail
