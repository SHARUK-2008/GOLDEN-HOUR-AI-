from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Emergency
from schemas import DispatchConfirmRequest, EmergencyResponse
from services.ambulance_service import (
    get_ambulance_by_id,
    list_all_ambulances,
    recommend_ambulances,
)
from services.hospital_service import (
    estimate_eta_minutes,
    get_hospital_by_id,
    haversine_km,
    infer_requirements,
    list_hospitals_with_distance,
    recommend_hospitals,
)

router = APIRouter(prefix="/dispatcher", tags=["Dispatcher"])


def _build_summary_report(
    emergency: Emergency,
    hospital: dict[str, Any] | None,
    ambulance: dict[str, Any] | None,
) -> dict[str, Any]:
    """Generate a structured emergency dispatch summary report."""
    reqs = infer_requirements(
        emergency.emergency_type,
        emergency.patient_condition,
        emergency.injury_details,
        emergency.severity,
    )
    distance_km: float | None = None
    eta_minutes: int | None = emergency.assigned_eta_minutes

    if hospital is not None:
        distance_km = round(
            haversine_km(
                emergency.latitude,
                emergency.longitude,
                hospital["latitude"],
                hospital["longitude"],
            ),
            2,
        )
        if eta_minutes is None:
            eta_minutes = estimate_eta_minutes(distance_km)

    return {
        "report_generated_at": datetime.now(timezone.utc).isoformat(),
        "data_notice": "Hospital and ambulance availability shown is SIMULATED for prototype demonstration.",
        "emergency": EmergencyResponse.model_validate(emergency).model_dump(),
        "clinical_requirements": reqs,
        "assigned_hospital": hospital,
        "assigned_ambulance": ambulance,
        "distance_km": distance_km,
        "estimated_arrival_minutes": eta_minutes,
        "summary_text": (
            f"Emergency #{emergency.emergency_id} ({emergency.emergency_type}, severity: {emergency.severity.upper()}) "
            f"at ({emergency.latitude:.4f}, {emergency.longitude:.4f}). "
            f"Patient: {emergency.patient_condition}. "
            + (
                f"Dispatched {ambulance['ambulance_id']} ({ambulance['unit_type']}) -> "
                f"{hospital['name']} ({distance_km} km, ETA ~{eta_minutes} min)."
                if hospital and ambulance
                else "Awaiting dispatcher approval of hospital and ambulance."
            )
        ),
    }


@router.get("/hospitals", summary="List all live and simulated Chennai hospitals")
def get_hospitals(
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return all live + simulated hospitals, optionally sorted by distance from lat/lng."""
    hospitals = list_hospitals_with_distance(lat, lng, db=db)
    return {
        "is_simulated": True,
        "count": len(hospitals),
        "hospitals": hospitals,
    }


@router.get("/ambulances", summary="List live and simulated ambulance fleet")
def get_ambulances(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return all registered live ambulances and simulated fleet units."""
    fleet = list_all_ambulances(db)
    return {
        "is_simulated": True,
        "count": len(fleet),
        "ambulances": fleet,
    }


@router.get(
    "/emergencies/{emergency_id}/recommendations",
    summary="Recommend best hospitals and ambulances for an emergency",
)
def get_recommendations(
    emergency_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compute ranked hospital and ambulance recommendations for dispatcher approval."""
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

    hospital_rec = recommend_hospitals(
        emergency_type=emergency.emergency_type,
        patient_condition=emergency.patient_condition,
        injury_details=emergency.injury_details,
        severity=emergency.severity,
        latitude=emergency.latitude,
        longitude=emergency.longitude,
        db=db,
    )
    ambulance_rec = recommend_ambulances(
        latitude=emergency.latitude,
        longitude=emergency.longitude,
        severity=emergency.severity,
        db=db,
    )

    return {
        "is_simulated": True,
        "emergency": EmergencyResponse.model_validate(emergency).model_dump(),
        "requirements": hospital_rec["requirements"],
        "recommended_hospitals": hospital_rec["hospitals"],
        "recommended_ambulances": ambulance_rec,
    }


@router.post(
    "/emergencies/{emergency_id}/dispatch",
    summary="Approve hospital & ambulance assignment and generate summary report",
)
def confirm_dispatch(
    payload: DispatchConfirmRequest,
    emergency_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Confirm human-approved hospital and ambulance dispatch in PostgreSQL."""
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

    hospital = get_hospital_by_id(payload.hospital_id, db=db)
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hospital {payload.hospital_id} not found.",
        )

    ambulance = get_ambulance_by_id(payload.ambulance_id, db=db)
    if ambulance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ambulance {payload.ambulance_id} not found.",
        )

    active_conflict = (
        db.query(Emergency)
        .filter(
            Emergency.assigned_ambulance_id == ambulance["ambulance_id"],
            Emergency.emergency_id != emergency_id,
            Emergency.status.notin_(["resolved", "cancelled"]),
        )
        .first()
    )
    if active_conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Ambulance {ambulance['ambulance_id']} already has active emergency "
                f"#{active_conflict.emergency_id}. Use atomic /assignments for concurrent offers."
            ),
        )

    dist_km = haversine_km(
        emergency.latitude,
        emergency.longitude,
        hospital["latitude"],
        hospital["longitude"],
    )
    eta_minutes = estimate_eta_minutes(dist_km)

    emergency.status = "dispatched"
    emergency.assigned_hospital_id = hospital["hospital_id"]
    emergency.assigned_hospital_name = hospital["name"]
    emergency.assigned_ambulance_id = ambulance["ambulance_id"]
    emergency.assigned_eta_minutes = eta_minutes

    try:
        db.commit()
        db.refresh(emergency)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save dispatch assignment.",
        ) from exc

    return _build_summary_report(emergency, hospital, ambulance)


@router.get(
    "/emergencies/{emergency_id}/summary",
    summary="Get structured emergency dispatch summary report",
)
def get_summary_report(
    emergency_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return a structured summary report for a given emergency."""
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

    hospital = (
        get_hospital_by_id(emergency.assigned_hospital_id, db=db)
        if emergency.assigned_hospital_id
        else None
    )
    ambulance = (
        get_ambulance_by_id(emergency.assigned_ambulance_id, db=db)
        if emergency.assigned_ambulance_id
        else None
    )
    return _build_summary_report(emergency, hospital, ambulance)
