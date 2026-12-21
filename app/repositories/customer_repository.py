from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer


def get_by_email(db: Session, email: str) -> Customer | None:
    return db.execute(select(Customer).where(Customer.email == email)).scalar_one_or_none()


def get(db: Session, customer_id: int) -> Customer | None:
    return db.get(Customer, customer_id)


def create(db: Session, full_name: str, email: str) -> Customer:
    customer = Customer(full_name=full_name, email=email)
    db.add(customer)
    db.flush()
    return customer


def get_or_create(db: Session, full_name: str, email: str) -> Customer:
    """Return the customer with this email, creating it if it does not exist.

    The email is unique (uq_customers_email), so concurrent reservations by the
    same customer collapse onto a single customer row. The insert happens in a
    SAVEPOINT so a unique-violation race only rolls back the savepoint, keeping
    the caller's outer transaction (e.g. a seat lock) intact.
    """
    customer = get_by_email(db, email)
    if customer is not None:
        return customer
    try:
        with db.begin_nested():
            customer = Customer(full_name=full_name, email=email)
            db.add(customer)
            db.flush()
        return customer
    except IntegrityError:
        customer = get_by_email(db, email)
        if customer is None:  # pragma: no cover - extremely defensive
            raise
        return customer
