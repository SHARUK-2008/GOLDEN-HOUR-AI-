"""Ambulance fleet registry (live PostgreSQL + simulated backup) and Assignment Engine."""

from typing import Any

from sqlalchemy.orm import Session

from models import Ambulance
from services.hospital_service import estimate_eta_minutes, haversine_km

SIMULATED_AMBULANCES: list[dict[str, Any]] = [
    {
        "ambulance_id": "AMB-TN01-108",
        "vehicle_number": "TN-01-G-4108",
        "unit_type": "ALS (Advanced Life Support)",
        "driver_name": "Karthik Raja",
        "paramedics": 2,
        "station_area": "Kundrathur (CIT Gate)",
        "latitude": 12.9740,
        "longitude": 80.0480,
        "equipment": ["Defibrillator", "Ventilator", "Oxygen", "Trauma Kit"],
        "status": "available",
        "is_simulated": True,
    },
    {
        "ambulance_id": "AMB-TN02-204",
        "vehicle_number": "TN-10-G-2204",
        "unit_type": "ALS (Cardiac & Trauma)",
        "driver_name": "Suresh Kumar",
        "paramedics": 2,
        "station_area": "Porur Junction",
        "latitude": 13.0358,
        "longitude": 80.1588,
        "equipment": ["Cardiac Monitor", "Defibrillator", "Ventilator", "Trauma Kit"],
        "status": "available",
        "is_simulated": True,
    },
    {
        "ambulance_id": "AMB-TN03-312",
        "vehicle_number": "TN-11-G-3312",
        "unit_type": "BLS (Basic Life Support)",
        "driver_name": "Muthuvel P",
        "paramedics": 1,
        "station_area": "Tambaram",
        "latitude": 12.9249,
        "longitude": 80.1000,
        "equipment": ["Oxygen", "Splints", "First-Aid Kit"],
        "status": "available",
        "is_simulated": True,
    },
    {
        "ambulance_id": "AMB-TN04-419",
        "vehicle_number": "TN-09-G-4419",
        "unit_type": "ALS (Advanced Life Support)",
        "driver_name": "Arun Prakash",
        "paramedics": 2,
        "station_area": "Chromepet",
        "latitude": 12.9516,
        "longitude": 80.1462,
        "equipment": ["Defibrillator", "Ventilator", "Oxygen", "Trauma Kit"],
        "status": "available",
        "is_simulated": True,
    },
    {
        "ambulance_id": "AMB-TN05-525",
        "vehicle_number": "TN-07-G-5525",
        "unit_type": "ALS (Critical Care)",
        "driver_name": "Vikram S",
        "paramedics": 2,
        "station_area": "Guindy",
        "latitude": 13.0067,
        "longitude": 80.2206,
        "equipment": ["Cardiac Monitor", "Ventilator", "Defibrillator", "Trauma Kit"],
        "status": "available",
        "is_simulated": True,
    },
]


def _db_ambulance_to_dict(amb: Ambulance) -> dict[str, Any]:
    """Convert an Ambulance ORM row into the standard fleet dictionary."""
    return {
        "ambulance_id": amb.ambulance_id,
        "vehicle_number": amb.vehicle_number,
        "unit_type": amb.unit_type,
        "driver_name": amb.ambulance_name,
        "paramedics": 2,
        "station_area": "Live Driver GPS",
        "latitude": amb.latitude,
        "longitude": amb.longitude,
        "equipment": ["Defibrillator", "Ventilator", "Oxygen", "Trauma Kit"],
        "status": amb.status,
        "is_simulated": False,
    }


def list_all_ambulances(db: Session | None = None) -> list[dict[str, Any]]:
    """Return live registered ambulances from PostgreSQL followed by simulated units."""
    fleet: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if db is not None:
        live_rows = db.query(Ambulance).order_by(Ambulance.updated_at.desc()).all()
        for row in live_rows:
            fleet.append(_db_ambulance_to_dict(row))
            seen_ids.add(row.ambulance_id)

    for sim in SIMULATED_AMBULANCES:
        if sim["ambulance_id"] not in seen_ids:
            fleet.append(dict(sim))
    return fleet


def recommend_ambulances(
    latitude: float,
    longitude: float,
    severity: str,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Rank available ambulances by live registration, proximity, and ALS/BLS."""
    prefer_als = severity.lower() in {"critical", "high"}
    ranked: list[dict[str, Any]] = []

    for amb in list_all_ambulances(db):
        if amb["status"] != "available":
            continue
        dist_km = round(haversine_km(latitude, longitude, amb["latitude"], amb["longitude"]), 2)
        eta_min = estimate_eta_minutes(dist_km)
        is_als = amb["unit_type"].startswith("ALS")
        live_bonus = 25.0 if not amb["is_simulated"] else 0.0
        score = round(
            max(0.0, 50.0 - dist_km * 1.5)
            + (20.0 if (prefer_als and is_als) else 8.0)
            + live_bonus,
            1,
        )

        entry = dict(amb)
        entry.update(
            {
                "distance_km": dist_km,
                "eta_minutes": eta_min,
                "match_score": score,
                "recommended": False,
            }
        )
        ranked.append(entry)

    ranked.sort(key=lambda a: a["match_score"], reverse=True)
    if ranked:
        ranked[0]["recommended"] = True
    return ranked


def get_ambulance_by_id(
    ambulance_id: str,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Look up an ambulance by ID in PostgreSQL first, then simulated fleet."""
    if db is not None:
        row = db.query(Ambulance).filter(Ambulance.ambulance_id == ambulance_id).first()
        if row is not None:
            return _db_ambulance_to_dict(row)

    for amb in SIMULATED_AMBULANCES:
        if amb["ambulance_id"] == ambulance_id:
            return dict(amb)
    return None
