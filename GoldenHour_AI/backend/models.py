from sqlalchemy import Column, DateTime, Float, Integer, String, Text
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
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
