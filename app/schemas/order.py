from datetime import datetime
from pydantic import BaseModel, Field


class OrderBase(BaseModel):
    pass


class OrderOut(BaseModel):
    id: int
    seat_id: int
    customer_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ReservationRequest(BaseModel):
    # The customer identity is captured once here and stored via a customers
    # row (get-or-create by email), so orders do not repeat customer details.
    customer_name: str = Field(min_length=1, max_length=200)
    customer_email: str = Field(min_length=3, max_length=320)


class ReservationResponse(BaseModel):
    ok: bool
    order_id: int
    seat_id: int
    customer_id: int
    customer_name: str
    customer_email: str
    message: str
