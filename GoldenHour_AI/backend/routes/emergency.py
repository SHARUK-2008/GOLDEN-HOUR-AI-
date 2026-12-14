from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Emergency
from schemas import (
    EmergencyCreate,
    EmergencyResponse,
    EmergencyStatus,
    EmergencyStatusUpdate,
)

router = APIRouter(prefix="/emergency", tags=["Emergencies"])


@router.post(
    "/report",
    response_model=EmergencyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report a new emergency",
)
def report_emergency(
    payload: EmergencyCreate,
    db: Session = Depends(get_db),
) -> Emergency:
    """Create a new emergency record in PostgreSQL."""
    emergency = Emergency(
        emergency_type=payload.emergency_type,
        patient_condition=payload.patient_condition,
        injury_details=payload.injury_details,
        latitude=payload.latitude,
        longitude=payload.longitude,
        severity=payload.severity,
        status="reported",
    )
    try:
        db.add(emergency)
        db.commit()
        db.refresh(emergency)
        return emergency
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save emergency report.",
        ) from exc


@router.get(
    "",
    response_model=list[EmergencyResponse],
    summary="List emergencies",
)
def list_emergencies(
    status_filter: EmergencyStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[Emergency]:
    """Retrieve emergency reports ordered from newest to oldest."""
    query = db.query(Emergency)
    if status_filter is not None:
        query = query.filter(Emergency.status == status_filter)
    return query.order_by(Emergency.created_at.desc()).limit(limit).all()


@router.get(
    "/{emergency_id}",
    response_model=EmergencyResponse,
    summary="Get an emergency by ID",
)
def get_emergency(
    emergency_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> Emergency:
    """Retrieve a single emergency record by its ID."""
    emergency = (
        db.query(Emergency)
        .filter(Emergency.emergency_id == emergency_id)
        .first()
    )
    if emergency is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Emergency with ID {emergency_id} not found.",
        )
    return emergency


@router.patch(
    "/{emergency_id}/status",
    response_model=EmergencyResponse,
    summary="Update emergency status",
)
def update_emergency_status(
    payload: EmergencyStatusUpdate,
    emergency_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> Emergency:
    """Update the workflow status of an existing emergency."""
    emergency = (
        db.query(Emergency)
        .filter(Emergency.emergency_id == emergency_id)
        .first()
    )
    if emergency is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Emergency with ID {emergency_id} not found.",
        )
    emergency.status = payload.status
    try:
        db.commit()
        db.refresh(emergency)
        return emergency
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update emergency status.",
        ) from exc
