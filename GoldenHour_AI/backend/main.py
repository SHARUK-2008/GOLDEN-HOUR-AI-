import asyncio
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import Base, SessionLocal, check_database_connection, engine
import models  # noqa: F401  Ensure SQLAlchemy models are registered before create_all
from routes.ambulance import router as ambulance_router
from routes.bystander import router as bystander_router
from routes.dispatcher import router as dispatcher_router
from routes.emergency import router as emergency_router
from routes.hospital import router as hospital_router
from routes.v2_coordination import router as v2_router
from services.coordination_service import seed_hyderabad_pilot_data
from services.geo_service import get_geo_backend_name, init_postgis
from services.realtime_service import broadcaster

load_dotenv()


def get_cors_origins() -> list[str]:
    """Parse comma-separated CORS origins from the environment."""
    raw_origins = os.getenv("CORS_ORIGINS", "*").strip()
    if not raw_origins or raw_origins == "*":
        return ["*"]
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create database tables, run idempotent migrations, enable PostGIS, and seed Hyderabad pilot data."""
    broadcaster.set_loop(asyncio.get_running_loop())
    init_postgis(engine)
    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_hospital_id VARCHAR(64);"
                    "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_hospital_name VARCHAR(200);"
                    "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_ambulance_id VARCHAR(64);"
                    "ALTER TABLE emergencies ADD COLUMN IF NOT EXISTS assigned_eta_minutes INTEGER;"
                    "ALTER TABLE gh_readiness_requests ADD COLUMN IF NOT EXISTS request_kind VARCHAR(24) DEFAULT 'primary';"
                )
            )
    db = SessionLocal()
    try:
        seed_hyderabad_pilot_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="GoldenHour AI",
    description="Failure-resilient emergency coordination platform (TEST NETWORK — Hyderabad Pilot).",
    version="2.0.0",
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
app.include_router(v2_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, object]:
    """Return service health and active backend capabilities."""
    return {
        "status": "ok",
        "service": "GoldenHour AI",
        "version": "2.1.0",
        "geo_backend": get_geo_backend_name(),
        "encryption": "fernet_aes128_hmac",
        "ws_active_connections": broadcaster.active_connections,
    }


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
