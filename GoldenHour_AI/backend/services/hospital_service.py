"""Simulated Chennai hospital registry and Hospital Recommendation Engine.

All hospital availability figures are explicitly marked as simulated for the
initial GoldenHour AI prototype.
"""

import math
from typing import Any

from sqlalchemy.orm import Session

from models import Hospital

SIMULATED_HOSPITALS: list[dict[str, Any]] = [
    {
        "hospital_id": "HOSP-CHN-01",
        "name": "Sri Ramachandra Medical Centre",
        "area": "Porur, Chennai",
        "latitude": 13.0382,
        "longitude": 80.1436,
        "er_available": True,
        "icu_beds_available": 14,
        "general_beds_available": 42,
        "specialties": ["cardiac", "neurology", "trauma", "burns", "orthopedics"],
        "equipment": ["Cath Lab", "CT Scan", "MRI", "Ventilator", "Trauma OT", "Blood Bank", "Burn Unit"],
        "doctors_on_duty": 18,
        "specialists_on_duty": ["Cardiologist", "Neurologist", "Trauma Surgeon", "Burn Specialist"],
        "phone": "+91-44-4592-8500",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-02",
        "name": "Saveetha Medical College Hospital",
        "area": "Thandalam, Chennai",
        "latitude": 13.0265,
        "longitude": 80.0169,
        "er_available": True,
        "icu_beds_available": 9,
        "general_beds_available": 35,
        "specialties": ["trauma", "orthopedics", "neurology", "general_emergency"],
        "equipment": ["CT Scan", "Ventilator", "Trauma OT", "Blood Bank", "Defibrillator"],
        "doctors_on_duty": 14,
        "specialists_on_duty": ["Trauma Surgeon", "Orthopedic Surgeon", "Neurologist"],
        "phone": "+91-44-6672-6612",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-03",
        "name": "MIOT International",
        "area": "Manapakkam, Chennai",
        "latitude": 13.0213,
        "longitude": 80.1852,
        "er_available": True,
        "icu_beds_available": 16,
        "general_beds_available": 28,
        "specialties": ["trauma", "cardiac", "neurology", "orthopedics"],
        "equipment": ["Cath Lab", "CT Scan", "MRI", "Ventilator", "Trauma OT", "Blood Bank"],
        "doctors_on_duty": 20,
        "specialists_on_duty": ["Cardiologist", "Neurosurgeon", "Trauma Surgeon", "Orthopedic Surgeon"],
        "phone": "+91-44-4200-2288",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-04",
        "name": "Dr. Rela Institute & Medical Centre",
        "area": "Chromepet, Chennai",
        "latitude": 12.9562,
        "longitude": 80.1394,
        "er_available": True,
        "icu_beds_available": 11,
        "general_beds_available": 24,
        "specialties": ["cardiac", "neurology", "trauma", "critical_care"],
        "equipment": ["Cath Lab", "CT Scan", "Ventilator", "Trauma OT", "Blood Bank", "ECMO"],
        "doctors_on_duty": 15,
        "specialists_on_duty": ["Cardiologist", "Neurologist", "Critical Care Specialist"],
        "phone": "+91-44-6666-7777",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-05",
        "name": "Hindu Mission Hospital",
        "area": "Tambaram, Chennai",
        "latitude": 12.9249,
        "longitude": 80.1145,
        "er_available": True,
        "icu_beds_available": 6,
        "general_beds_available": 19,
        "specialties": ["cardiac", "orthopedics", "general_emergency"],
        "equipment": ["Cath Lab", "Ventilator", "Defibrillator", "Blood Bank", "X-Ray"],
        "doctors_on_duty": 10,
        "specialists_on_duty": ["Cardiologist", "General Surgeon"],
        "phone": "+91-44-2226-2244",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-06",
        "name": "SRM Medical College Hospital",
        "area": "Potheri, Chennai",
        "latitude": 12.8231,
        "longitude": 80.0444,
        "er_available": True,
        "icu_beds_available": 12,
        "general_beds_available": 48,
        "specialties": ["trauma", "cardiac", "burns", "general_emergency"],
        "equipment": ["CT Scan", "Ventilator", "Burn Unit", "Blood Bank", "Trauma OT"],
        "doctors_on_duty": 16,
        "specialists_on_duty": ["Trauma Surgeon", "Cardiologist", "Burn Specialist"],
        "phone": "+91-44-4743-2345",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-07",
        "name": "SIMS Hospital",
        "area": "Vadapalani, Chennai",
        "latitude": 13.0500,
        "longitude": 80.2121,
        "er_available": True,
        "icu_beds_available": 10,
        "general_beds_available": 22,
        "specialties": ["neurology", "cardiac", "trauma", "orthopedics"],
        "equipment": ["Cath Lab", "CT Scan", "MRI", "Ventilator", "Blood Bank"],
        "doctors_on_duty": 14,
        "specialists_on_duty": ["Neurologist", "Cardiologist", "Trauma Surgeon"],
        "phone": "+91-44-2000-2001",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-08",
        "name": "Apollo Hospitals",
        "area": "Greams Road, Chennai",
        "latitude": 13.0633,
        "longitude": 80.2518,
        "er_available": True,
        "icu_beds_available": 18,
        "general_beds_available": 30,
        "specialties": ["cardiac", "neurology", "trauma", "burns"],
        "equipment": ["Cath Lab", "CT Scan", "MRI", "Ventilator", "Trauma OT", "Burn Unit", "Blood Bank"],
        "doctors_on_duty": 24,
        "specialists_on_duty": ["Senior Cardiologist", "Neurosurgeon", "Trauma Surgeon"],
        "phone": "+91-44-2829-3333",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-09",
        "name": "Kilpauk Medical College Hospital",
        "area": "Kilpauk, Chennai",
        "latitude": 13.0793,
        "longitude": 80.2422,
        "er_available": True,
        "icu_beds_available": 8,
        "general_beds_available": 55,
        "specialties": ["burns", "trauma", "general_emergency"],
        "equipment": ["Burn Unit", "Ventilator", "Trauma OT", "Blood Bank"],
        "doctors_on_duty": 15,
        "specialists_on_duty": ["Burn Specialist", "Trauma Surgeon"],
        "phone": "+91-44-2641-2979",
        "is_simulated": True,
    },
    {
        "hospital_id": "HOSP-CHN-10",
        "name": "Kundrathur Emergency Care & CHC",
        "area": "Kundrathur (Near CIT), Chennai",
        "latitude": 12.9977,
        "longitude": 80.0972,
        "er_available": True,
        "icu_beds_available": 2,
        "general_beds_available": 14,
        "specialties": ["general_emergency", "first_line_stabilization"],
        "equipment": ["Defibrillator", "Oxygen Support", "Basic Trauma Kit"],
        "doctors_on_duty": 4,
        "specialists_on_duty": ["Emergency Medical Officer"],
        "phone": "+91-44-2478-0108",
        "is_simulated": True,
    },
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two GPS points in kilometers."""
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_eta_minutes(distance_km: float) -> int:
    """Estimate urban ambulance travel time in minutes (~30 km/h average)."""
    return max(4, round((distance_km / 30.0) * 60))


def infer_requirements(
    emergency_type: str,
    patient_condition: str,
    injury_details: str | None,
    severity: str,
) -> dict[str, Any]:
    """Derive required medical specialties, equipment, and ICU need."""
    text = f"{emergency_type} {patient_condition} {injury_details or ''}".lower()
    requires_icu = severity.lower() in {"critical", "high"}

    if any(k in text for k in ("cardiac", "heart", "chest pain", "unconscious")):
        return {
            "required_specialty": "cardiac",
            "required_equipment": ["Cath Lab", "Defibrillator", "Ventilator"],
            "requires_icu": True,
        }
    if any(k in text for k in ("stroke", "nerve", "neuro", "seizure", "head")):
        return {
            "required_specialty": "neurology",
            "required_equipment": ["CT Scan", "MRI", "Ventilator"],
            "requires_icu": True,
        }
    if any(k in text for k in ("burn", "fire", "scald")):
        return {
            "required_specialty": "burns",
            "required_equipment": ["Burn Unit", "Ventilator"],
            "requires_icu": requires_icu,
        }
    if any(k in text for k in ("accident", "bleed", "fracture", "trauma", "crash")):
        return {
            "required_specialty": "trauma",
            "required_equipment": ["Trauma OT", "CT Scan", "Blood Bank"],
            "requires_icu": requires_icu,
        }
    return {
        "required_specialty": "general_emergency",
        "required_equipment": ["Ventilator", "Defibrillator"],
        "requires_icu": requires_icu,
    }


def _db_hospital_to_dict(hosp: Hospital) -> dict[str, Any]:
    """Convert a Hospital ORM row into the standard hospital dictionary."""
    return {
        "hospital_id": hosp.hospital_id,
        "name": hosp.name,
        "area": hosp.area,
        "latitude": hosp.latitude,
        "longitude": hosp.longitude,
        "er_available": hosp.er_available,
        "icu_beds_available": hosp.icu_beds_available,
        "general_beds_available": hosp.general_beds_available,
        "specialties": list(hosp.specialties or []),
        "equipment": list(hosp.equipment or []),
        "doctors_on_duty": hosp.doctors_on_duty,
        "specialists_on_duty": list(hosp.specialists_on_duty or []),
        "phone": hosp.phone,
        "is_simulated": False,
    }


def list_all_hospitals(db: Session | None = None) -> list[dict[str, Any]]:
    """Return live registered hospitals from PostgreSQL plus simulated Chennai hospitals."""
    hospitals: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if db is not None:
        rows = db.query(Hospital).order_by(Hospital.updated_at.desc()).all()
        for row in rows:
            hospitals.append(_db_hospital_to_dict(row))
            seen_ids.add(row.hospital_id)

    for sim in SIMULATED_HOSPITALS:
        if sim["hospital_id"] not in seen_ids:
            hospitals.append(dict(sim))
    return hospitals


def list_hospitals_with_distance(
    latitude: float | None = None,
    longitude: float | None = None,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Return all hospitals (live + simulated), optionally enriched with distance/ETA."""
    results: list[dict[str, Any]] = []
    for hosp in list_all_hospitals(db):
        item = dict(hosp)
        if latitude is not None and longitude is not None:
            dist = round(haversine_km(latitude, longitude, hosp["latitude"], hosp["longitude"]), 2)
            item["distance_km"] = dist
            item["eta_minutes"] = estimate_eta_minutes(dist)
        results.append(item)
    if latitude is not None and longitude is not None:
        results.sort(key=lambda h: h["distance_km"])
    return results


def recommend_hospitals(
    emergency_type: str,
    patient_condition: str,
    injury_details: str | None,
    severity: str,
    latitude: float,
    longitude: float,
    db: Session | None = None,
) -> dict[str, Any]:
    """Filter eligible hospitals by critical needs and rank the best matches."""
    reqs = infer_requirements(emergency_type, patient_condition, injury_details, severity)
    req_spec = reqs["required_specialty"]
    req_equip = reqs["required_equipment"]
    requires_icu = reqs["requires_icu"]

    ranked: list[dict[str, Any]] = []
    for hosp in list_all_hospitals(db):
        if not hosp["er_available"]:
            continue
        if requires_icu and hosp["icu_beds_available"] <= 0:
            continue
        if hosp["general_beds_available"] <= 0:
            continue

        dist_km = round(haversine_km(latitude, longitude, hosp["latitude"], hosp["longitude"]), 2)
        eta_min = estimate_eta_minutes(dist_km)

        specialty_match = req_spec in hosp["specialties"]
        matched_equip = [eq for eq in req_equip if eq in hosp["equipment"]]
        equip_ratio = len(matched_equip) / max(1, len(req_equip))

        # Weighted clinical + proximity score (0 - 100)
        proximity_score = max(0.0, 35.0 - (dist_km * 1.1))
        specialty_score = 30.0 if specialty_match else 8.0
        equip_score = equip_ratio * 20.0
        capacity_score = min(15.0, hosp["icu_beds_available"] * 0.9 + hosp["doctors_on_duty"] * 0.25)
        live_bonus = 6.0 if not hosp["is_simulated"] else 0.0
        total_score = round(proximity_score + specialty_score + equip_score + capacity_score + live_bonus, 1)

        reasons: list[str] = []
        if specialty_match:
            reasons.append(f"Has {req_spec.replace('_', ' ')} specialty")
        if matched_equip:
            reasons.append(f"Equipment ready: {', '.join(matched_equip)}")
        reasons.append(f"{hosp['icu_beds_available']} ICU beds & {hosp['doctors_on_duty']} doctors on duty")
        reasons.append(f"{dist_km} km away (~{eta_min} min)")

        entry = dict(hosp)
        entry.update(
            {
                "distance_km": dist_km,
                "eta_minutes": eta_min,
                "match_score": total_score,
                "specialty_match": specialty_match,
                "matched_equipment": matched_equip,
                "match_reasons": reasons,
                "recommended": False,
            }
        )
        ranked.append(entry)

    ranked.sort(key=lambda h: h["match_score"], reverse=True)
    if ranked:
        ranked[0]["recommended"] = True

    return {
        "requirements": reqs,
        "hospitals": ranked,
    }


def get_hospital_by_id(
    hospital_id: str,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Look up a hospital by ID in PostgreSQL first, then simulated registry."""
    if db is not None:
        row = db.query(Hospital).filter(Hospital.hospital_id == hospital_id).first()
        if row is not None:
            return _db_hospital_to_dict(row)

    for hosp in SIMULATED_HOSPITALS:
        if hosp["hospital_id"] == hospital_id:
            return dict(hosp)
    return None
