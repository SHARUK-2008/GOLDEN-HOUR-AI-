import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import Base, check_database_connection, engine
import models  # noqa: F401  Ensure SQLAlchemy models are registered before create_all
from routes.ambulance import router as ambulance_router
from routes.bystander import router as bystander_router
from routes.dispatcher import router as dispatcher_router
from routes.emergency import router as emergency_router
from routes.hospital import router as hospital_router

load_dotenv()


def get_cors_origins() -> list[str]:
    """Parse comma-separated CORS origins from the environment."""
    raw_origins = os.getenv("CORS_ORIGINS", "*").strip()
    if not raw_origins or raw_origins == "*":
        return ["*"]
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create database tables and ensure Day 3 columns exist on startup."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        for ddl in (
            "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_hospital_id VARCHAR(64)",
            "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_hospital_name VARCHAR(200)",
            "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_ambulance_id VARCHAR(64)",
            "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_eta_minutes INTEGER",
        ):
            connection.execute(text(ddl))
    yield


app = FastAPI(
    title="GoldenHour AI",
    description="AI-powered emergency coordination platform backend.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(emergency_router)
app.include_router(bystander_router)
app.include_router(dispatcher_router)
app.include_router(ambulance_router)
app.include_router(hospital_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "service": "GoldenHour AI"}


@app.get("/health/db", tags=["Health"])
def database_health_check() -> dict[str, str]:
    """Verify connectivity to the PostgreSQL database."""
    try:
        check_database_connection()
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed.",
        ) from exc


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
