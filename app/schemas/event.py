from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class EventBase(BaseModel):
    name: str
    location: str
    event_date: datetime


class EventCreate(EventBase):
    pass


class EventOut(EventBase):
    id: int

    class Config:
        from_attributes = True


class EventList(BaseModel):
    events: list[EventOut]
