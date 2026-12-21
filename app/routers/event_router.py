from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.event_repository import get_event, list_events
from app.repositories.seat_repository import get_available_seats
from app.schemas.event import EventOut, EventList
from app.schemas.seat import SeatAvailable, SeatOut

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=EventList)
def list_events_endpoint(db: Session = Depends(get_db)):
    return {"events": list_events(db)}


@router.get("/{event_id}", response_model=EventOut)
def get_event_endpoint(event_id: int, db: Session = Depends(get_db)):
    event = get_event(db, event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return event


@router.get("/{event_id}/seats/available", response_model=SeatAvailable)
def available_seats(
    event_id: int,
    db: Session = Depends(get_db),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    if get_event(db, event_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")

    seats, total = get_available_seats(db, event_id, limit=limit, offset=offset)
    return SeatAvailable(
        event_id=event_id,
        count=total,
        limit=limit,
        offset=offset,
        seats=[SeatOut.model_validate(s) for s in seats],
    )
