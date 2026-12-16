import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Emergency, Hospital
from schemas import EmergencyResponse, HospitalLoginRequest, HospitalResourcesUpdate
from services.ambulance_service import get_ambulance_by_id
from services.hospital_service import (
    estimate_eta_minutes,
    get_hospital_by_id,
    haversine_km,
    infer_requirements,
)

router = APIRouter(prefix="/hospital", tags=["Hospital"])

PRE_ARRIVAL_ALERT_KM = 1.0


def _make_hospital_id(name: str) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:18]
    return f"HOSP-LIVE-{slug or 'UNIT'}"


@router.post("/login", summary="Register or log in a hospital with location and resources")
def hospital_login(
    payload: HospitalLoginRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Register a live hospital or update its location and initial resources."""
    hospital_id = (payload.hospital_id or _make_hospital_id(payload.name)).strip().upper()
    existing = db.query(Hospital).filter(Hospital.hospital_id == hospital_id).first()

    if existing is None:
        existing = Hospital(
            hospital_id=hospital_id,
            name=payload.name.strip(),
            area=payload.area.strip() or "Chennai",
            latitude=payload.latitude,
            longitude=payload.longitude,
            er_available=payload.er_available,
            icu_beds_available=payload.icu_beds_available,
            general_beds_available=payload.general_beds_available,
            specialties=payload.specialties,
            equipment=payload.equipment,
            doctors_on_duty=payload.doctors_on_duty,
            specialists_on_duty=payload.specialists_on_duty,
            phone=payload.phone,
            is_simulated=False,
        )
        db.add(existing)
    else:
        existing.name = payload.name.strip()
        existing.area = payload.area.strip() or existing.area
        existing.latitude = payload.latitude
        existing.longitude = payload.longitude
        existing.er_available = payload.er_available
        existing.icu_beds_available = payload.icu_beds_available
        existing.general_beds_available = payload.general_beds_available
        existing.doctors_on_duty = payload.doctors_on_duty
        existing.specialties = payload.specialties
        existing.equipment = payload.equipment
        existing.specialists_on_duty = payload.specialists_on_duty
        existing.phone = payload.phone

    try:
        db.commit()
        db.refresh(existing)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save hospital registration.",
        ) from exc

    return get_hospital_by_id(existing.hospital_id, db=db) or {}


@router.patch("/{hospital_id}/resources", summary="Update live hospital bed and doctor availability")
def update_hospital_resources(
    payload: HospitalResourcesUpdate,
    hospital_id: str = Path(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update ICU beds, general beds, ER status, and doctors on duty."""
    hosp = db.query(Hospital).filter(Hospital.hospital_id == hospital_id.upper()).first()
    if hosp is None:
        # Allow simulated hospital IDs to be promoted to live DB rows when staff edit them.
        sim = get_hospital_by_id(hospital_id)
        if sim is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Hospital {hospital_id} not found.",
            )
        hosp = Hospital(
            hospital_id=sim["hospital_id"],
            name=sim["name"],
            area=sim["area"],
            latitude=sim["latitude"],
            longitude=sim["longitude"],
            er_available=sim["er_available"],
            icu_beds_available=sim["icu_beds_available"],
            general_beds_available=sim["general_beds_available"],
            specialties=sim["specialties"],
            equipment=sim["equipment"],
            doctors_on_duty=sim["doctors_on_duty"],
            specialists_on_duty=sim["specialists_on_duty"],
            phone=sim["phone"],
            is_simulated=False,
        )
        db.add(hosp)

    if payload.er_available is not None:
        hosp.er_available = payload.er_available
    if payload.icu_beds_available is not None:
        hosp.icu_beds_available = payload.icu_beds_available
    if payload.general_beds_available is not None:
        hosp.general_beds_available = payload.general_beds_available
    if payload.doctors_on_duty is not None:
        hosp.doctors_on_duty = payload.doctors_on_duty

    try:
        db.commit()
        db.refresh(hosp)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update hospital resources.",
        ) from exc

    return get_hospital_by_id(hosp.hospital_id, db=db) or {}


@router.get("/{hospital_id}/incoming", summary="Get incoming patients and 1 km pre-arrival alerts")
def get_incoming_patients(
    hospital_id: str = Path(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return active incoming emergencies and trigger <= 1 km pre-arrival alerts."""
    hospital = get_hospital_by_id(hospital_id, db=db)
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hospital {hospital_id} not found.",
        )

    rows = (
        db.query(Emergency)
        .filter(
            Emergency.assigned_hospital_id == hospital["hospital_id"],
            Emergency.status.notin_(["resolved", "cancelled"]),
        )
        .order_by(Emergency.created_at.desc())
        .all()
    )

    incoming: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []

    for em in rows:
        amb = (
            get_ambulance_by_id(em.assigned_ambulance_id, db=db)
            if em.assigned_ambulance_id
            else None
        )
        amb_distance_km: float | None = None
        amb_eta_min: int | None = em.assigned_eta_minutes
        pre_arrival_alert = False

        if amb is not None:
            amb_distance_km = round(
                haversine_km(
                    amb["latitude"],
                    amb["longitude"],
                    hospital["latitude"],
                    hospital["longitude"],
                ),
                2,
            )
            amb_eta_min = estimate_eta_minutes(amb_distance_km)
            pre_arrival_alert = amb_distance_km <= PRE_ARRIVAL_ALERT_KM

        reqs = infer_requirements(
            em.emergency_type,
            em.patient_condition,
            em.injury_details,
            em.severity,
        )

        item = {
            "emergency": EmergencyResponse.model_validate(em).model_dump(),
            "ambulance": amb,
            "clinical_requirements": reqs,
            "ambulance_distance_km": amb_distance_km,
            "eta_minutes": amb_eta_min,
            "pre_arrival_alert": pre_arrival_alert,
        }
        incoming.append(item)
        if pre_arrival_alert:
            alerts.append(
                {
                    "emergency_id": em.emergency_id,
                    "ambulance_id": amb["ambulance_id"] if amb else None,
                    "distance_km": amb_distance_km,
                    "message": (
                        f"ALERT: Ambulance {amb['ambulance_id']} is {amb_distance_km} km away "
                        f"from {hospital['name']}! Prepare {reqs['required_specialty'].upper()} / ER bay."
                    ),
                }
            )

    return {
        "hospital": hospital,
        "incoming_count": len(incoming),
        "pre_arrival_alerts": alerts,
        "incoming_patients": incoming,
    }
