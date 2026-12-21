from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # One order per seat: the UNIQUE constraint on seat_id is the final
    # database-level guarantee that a seat can never be reserved twice.
    seat_id: Mapped[int] = mapped_column(
        ForeignKey("seats.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    # A customer may place many orders; an order belongs to exactly one customer.
    # RESTRICT on delete: we never silently delete a customer's purchase history.
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    seat: Mapped["Seat"] = relationship(back_populates="order")
    customer: Mapped["Customer"] = relationship(back_populates="orders")

    __table_args__ = (
        UniqueConstraint("seat_id", name="uq_orders_seat_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Order(id={self.id}, seat_id={self.seat_id}, customer_id={self.customer_id})>"
