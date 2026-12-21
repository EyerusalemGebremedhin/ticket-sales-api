from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.seat import Seat


def get_event(db: Session, event_id: int) -> Event | None:
    return db.get(Event, event_id)


def list_events(db: Session) -> list[Event]:
    return db.query(Event).order_by(Event.id.asc()).all()


def get_seat(db: Session, seat_id: int) -> Seat | None:
    return db.get(Seat, seat_id)
