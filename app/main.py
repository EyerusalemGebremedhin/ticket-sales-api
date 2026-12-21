from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.database import Base, engine
from app.routers import event_router, reservation_router, seat_router

# Import all models so the SQLAlchemy metadata is complete before create_all.
from app import models  # noqa: E402,F401

logger = get_logger(__name__)

# Create tables on startup (dev convenience). In production Alembic migrations
# manage the schema; create_all uses checkfirst=True so it is a no-op when the
# migration has already created the tables.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Ticket Sales API",
    description=(
        "Reserve seats for events with PostgreSQL-backed concurrency safety. "
        "Shows available seats and prevents double booking with a database-level "
        "UNIQUE constraint plus transactional row locking."
    ),
    version="1.0.0",
)

app.include_router(event_router.router)
app.include_router(seat_router.router)
app.include_router(reservation_router.router)


@app.on_event("startup")
def on_startup() -> None:
    logger.info(
        "Ticket Sales API starting (env=%s port=%s)",
        settings.APP_ENV,
        settings.PORT,
    )


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
