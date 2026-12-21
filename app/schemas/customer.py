from datetime import datetime
from pydantic import BaseModel


class CustomerBase(BaseModel):
    full_name: str
    email: str


class CustomerCreate(CustomerBase):
    pass


class CustomerOut(CustomerBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
