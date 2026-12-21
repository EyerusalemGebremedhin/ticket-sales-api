from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings

# Synchronous engine using psycopg2. PostgreSQL transactions and row-level
# locking (SELECT ... FOR UPDATE) are used to guarantee safe concurrent
# reservations; the database-level UNIQUE constraint on orders.seat_id is the
# final guarantee that a seat can never be reserved twice.
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Yield a SQLAlchemy session and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
