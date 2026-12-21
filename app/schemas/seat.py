from datetime import datetime
from pydantic import BaseModel


class SeatBase(BaseModel):
    seat_number: str


class SeatOut(SeatBase):
    id: int
    event_id: int

    class Config:
        from_attributes = True


class SeatAvailable(BaseModel):
    event_id: int
    count: int
    limit: int
    offset: int
    seats: list[SeatOut]


class OrderInSeat(BaseModel):
    order_id: int
    customer_name: str
    customer_email: str
    created_at: datetime

    class Config:
        from_attributes = True


class SeatDetail(SeatOut):
    reserved: bool
    order: OrderInSeat | None = None
