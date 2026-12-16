from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Ambulance, Emergency
from schemas import AmbulanceLoginRequest, EmergencyResponse
from services.ambulance_service import get_ambulance_by_id
from services.hospital_service import estimate_eta_minutes, get_hospital_by_id, haversine_km

router = APIRouter(prefix="/ambulance", tags=["Ambulance Driver"])


@router.post("/login", summary="Register or log in an ambulance unit with live GPS")
def driver_login(
    payload: AmbulanceLoginRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Register or update an ambulance driver's name, van ID, and current GPS."""
    van_id = payload.van_id.upper()
    existing = db.query(Ambulance).filter(Ambulance.ambulance_id == van_id).first()

    if existing is None:
        existing = Ambulance(
            ambulance_id=van_id,
            ambulance_name=payload.ambulance_name,
            vehicle_number=van_id,
            unit_type=payload.unit_type,
            latitude=payload.latitude,
            longitude=payload.longitude,
            status="available",
            is_simulated=False,
        )
        db.add(existing)
    else:
        existing.ambulance_name = payload.ambulance_name
        existing.unit_type = payload.unit_type
        existing.latitude = payload.latitude
        existing.longitude = payload.longitude

    try:
        db.commit()
        db.refresh(existing)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register ambulance.",
        ) from exc

    return {
        "ambulance_id": existing.ambulance_id,
        "ambulance_name": existing.ambulance_name,
        "vehicle_number": existing.vehicle_number,
        "unit_type": existing.unit_type,
        "latitude": existing.latitude,
        "longitude": existing.longitude,
        "status": existing.status,
        "is_simulated": existing.is_simulated,
    }


@router.patch("/{van_id}/location", summary="Update ambulance live GPS coordinates")
def update_location(
    van_id: str = Path(..., min_length=1),
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update current GPS coordinates for a registered ambulance."""
    amb = db.query(Ambulance).filter(Ambulance.ambulance_id == van_id.upper()).first()
    if amb is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ambulance {van_id} not found.",
        )
    amb.latitude = latitude
    amb.longitude = longitude
    db.commit()
    db.refresh(amb)
    return {
        "ambulance_id": amb.ambulance_id,
        "latitude": amb.latitude,
        "longitude": amb.longitude,
    }


@router.get("/{van_id}/assignment", summary="Fetch active emergency & hospital assignment for driver")
def get_driver_assignment(
    van_id: str = Path(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return the ambulance unit and its currently assigned emergency + hospital report."""
    normalized_id = van_id.upper()
    ambulance = get_ambulance_by_id(normalized_id, db=db)
    if ambulance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ambulance {van_id} is not registered.",
        )

    emergency = (
        db.query(Emergency)
        .filter(
            Emergency.assigned_ambulance_id == normalized_id,
            Emergency.status.notin_(["resolved", "cancelled"]),
        )
        .order_by(Emergency.created_at.desc())
        .first()
    )

    if emergency is None:
        return {
            "ambulance": ambulance,
            "has_assignment": False,
            "emergency": None,
            "hospital": None,
            "distance_to_patient_km": None,
            "eta_to_patient_minutes": None,
            "distance_to_hospital_km": None,
        }

    hospital = (
        get_hospital_by_id(emergency.assigned_hospital_id, db=db)
        if emergency.assigned_hospital_id
        else None
    )
    dist_patient = round(
        haversine_km(
            ambulance["latitude"],
            ambulance["longitude"],
            emergency.latitude,
            emergency.longitude,
        ),
        2,
    )
    eta_patient = estimate_eta_minutes(dist_patient)
    dist_hospital = (
        round(
            haversine_km(
                emergency.latitude,
                emergency.longitude,
                hospital["latitude"],
                hospital["longitude"],
            ),
            2,
        )
        if hospital
        else None
    )

    return {
        "ambulance": ambulance,
        "has_assignment": True,
        "emergency": EmergencyResponse.model_validate(emergency).model_dump(),
        "hospital": hospital,
        "distance_to_patient_km": dist_patient,
        "eta_to_patient_minutes": eta_patient,
        "distance_to_hospital_km": dist_hospital,
    }
