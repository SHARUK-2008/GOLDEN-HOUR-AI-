from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.sql import func

from database import Base


class Emergency(Base):
    """SQLAlchemy model for the emergencies table."""

    __tablename__ = "emergencies"

    emergency_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    emergency_type = Column(String(100), nullable=False, index=True)
    patient_condition = Column(Text, nullable=False)
    injury_details = Column(Text, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    severity = Column(String(50), nullable=False, index=True)
    status = Column(String(50), nullable=False, default="reported", index=True)
    assigned_hospital_id = Column(String(64), nullable=True)
    assigned_hospital_name = Column(String(200), nullable=True)
    assigned_ambulance_id = Column(String(64), nullable=True)
    assigned_eta_minutes = Column(Integer, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Ambulance(Base):
    """SQLAlchemy model for registered ambulance drivers/units."""

    __tablename__ = "ambulances"

    ambulance_id = Column(String(64), primary_key=True, index=True)
    ambulance_name = Column(String(120), nullable=False)
    vehicle_number = Column(String(64), nullable=False)
    unit_type = Column(String(80), nullable=False, default="ALS (Registered Unit)")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String(50), nullable=False, default="available", index=True)
    is_simulated = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Hospital(Base):
    """SQLAlchemy model for live registered hospitals."""

    __tablename__ = "hospitals"

    hospital_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    area = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    er_available = Column(Boolean, nullable=False, default=True)
    icu_beds_available = Column(Integer, nullable=False, default=5)
    general_beds_available = Column(Integer, nullable=False, default=20)
    specialties = Column(JSON, nullable=False, default=list)
    equipment = Column(JSON, nullable=False, default=list)
    doctors_on_duty = Column(Integer, nullable=False, default=6)
    specialists_on_duty = Column(JSON, nullable=False, default=list)
    phone = Column(String(64), nullable=False, default="+91-44-0000-0108")
    is_simulated = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
