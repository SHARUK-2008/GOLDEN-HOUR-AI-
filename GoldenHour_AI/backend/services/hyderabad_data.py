"""Hyderabad facility directory seed (public names only) + fictional SIM-A/B/C test units.

Strict data hygiene:
- Official Telangana directory entries carry is_directory_only=True,
  outbound_enabled=False, and NO invented live bed availability.
- Published teaching-hospital bed strength (DME table) is descriptive only.
- All scripted accepts, stale updates, limitations, and withdrawals belong
  exclusively to fictional facilities SIM-A, SIM-B, and SIM-C.
"""

from __future__ import annotations

from typing import Any

# Public names following the Telangana government contact directory [10–11].
HYDERABAD_PUBLIC_DIRECTORY: list[dict[str, Any]] = [
    {
        "facility_id": "HYD-01",
        "name": "Osmania General Hospital",
        "area": "Afzalgunj, Hyderabad",
        "latitude": 17.3753,
        "longitude": 78.4744,
        "published_bed_strength": 1168,
        "directory_source": "Telangana Govt Contact Directory / DME Table [10-11]",
        "directory_status": "Official directory; verify facility/entrance before onboarding.",
        "permanent_capabilities": ["general_emergency", "trauma", "neurology", "cardiac"],
    },
    {
        "facility_id": "HYD-02",
        "name": "NIMS",
        "area": "Punjagutta, Hyderabad",
        "latitude": 17.4229,
        "longitude": 78.4519,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Not confirmed in DME table; contact directory entry only.",
        "permanent_capabilities": ["general_emergency", "trauma", "cardiac", "neurology"],
    },
    {
        "facility_id": "HYD-03",
        "name": "Niloufer Hospital-Red Hills",
        "area": "Red Hills, Hyderabad",
        "latitude": 17.4018,
        "longitude": 78.4631,
        "published_bed_strength": 1000,
        "directory_source": "Telangana Govt Contact Directory / DME Table [10-11]",
        "directory_status": "Official directory; verify pediatric emergency pathway.",
        "permanent_capabilities": ["pediatric_emergency"],
    },
    {
        "facility_id": "HYD-04",
        "name": "Govt Maternity Hospital, Sulthan Bazar",
        "area": "Sultan Bazar, Hyderabad",
        "latitude": 17.3887,
        "longitude": 78.4840,
        "published_bed_strength": 160,
        "directory_source": "Telangana Govt Contact Directory / DME Table [10-11]",
        "directory_status": "Official directory; verify obstetric services.",
        "permanent_capabilities": ["obstetric"],
    },
    {
        "facility_id": "HYD-05",
        "name": "Govt Maternity Hospital, Nayapool",
        "area": "Nayapool, Hyderabad",
        "latitude": 17.3721,
        "longitude": 78.4775,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only.",
        "permanent_capabilities": ["obstetric"],
    },
    {
        "facility_id": "HYD-06",
        "name": "MNJ Cancer Hospital, Red Hills",
        "area": "Red Hills, Hyderabad",
        "latitude": 17.4004,
        "longitude": 78.4607,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only (oncology).",
        "permanent_capabilities": ["oncology"],
    },
    {
        "facility_id": "HYD-07",
        "name": "T.B & Chest Hospital, Erragadda",
        "area": "Erragadda, Hyderabad",
        "latitude": 17.4508,
        "longitude": 78.4278,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only (pulmonary).",
        "permanent_capabilities": ["pulmonary"],
    },
    {
        "facility_id": "HYD-08",
        "name": "ENT, Koti",
        "area": "Koti, Hyderabad",
        "latitude": 17.3849,
        "longitude": 78.4832,
        "published_bed_strength": 125,
        "directory_source": "Telangana Govt Contact Directory / DME Table [10-11]",
        "directory_status": "Official directory; verify relevant capability.",
        "permanent_capabilities": ["ent"],
    },
    {
        "facility_id": "HYD-09",
        "name": "S.D. Eye Hospital, Mehdipatnam",
        "area": "Mehdipatnam, Hyderabad",
        "latitude": 17.3948,
        "longitude": 78.4397,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only (ophthalmology).",
        "permanent_capabilities": ["ophthalmology"],
    },
    {
        "facility_id": "HYD-10",
        "name": "Barkas Hospital",
        "area": "Barkas, Hyderabad",
        "latitude": 17.3264,
        "longitude": 78.4864,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only.",
        "permanent_capabilities": ["general_emergency"],
    },
    {
        "facility_id": "HYD-11",
        "name": "Golconda Hospital",
        "area": "Golconda, Hyderabad",
        "latitude": 17.3833,
        "longitude": 78.4011,
        "published_bed_strength": None,
        "directory_source": "Telangana Govt Contact Directory [11]",
        "directory_status": "Official directory entry only.",
        "permanent_capabilities": ["general_emergency"],
    },
    {
        "facility_id": "HYD-12",
        "name": "Gandhi Hospital, Secunderabad",
        "area": "Musheerabad, Secunderabad",
        "latitude": 17.4241,
        "longitude": 78.5044,
        "published_bed_strength": 1012,
        "directory_source": "Telangana DME Bed Strength Table [10]",
        "directory_status": "Official teaching hospital; directory only until onboarding.",
        "permanent_capabilities": ["general_emergency", "trauma", "cardiac", "neurology"],
    },
]

# Strictly fictional test facilities matching the 21-page spec (p. 17) verbatim.
FICTIONAL_SIM_FACILITIES: list[dict[str, Any]] = [
    {
        "facility_id": "SIM-A",
        "name": "SIM-A – North Response Centre",
        "area": "North Corridor (Fictional Test Zone)",
        "latitude": 17.4450,
        "longitude": 78.4680,
        "permanent_capabilities": ["Trauma OT", "ICU", "CT Scan", "Ventilator", "Blood Bank"],
        "initial_age_seconds": 800,  # Stale beyond 300 s freshness window!
        "initial_resources": {
            "ICU": "2 available (stale snapshot)",
            "Trauma OT": "Ready (stale snapshot)",
            "CT Scan": "Available (stale snapshot)",
            "Blood Bank": "Available (stale snapshot)",
        },
        "scripted_role": "Stale capacity (800 s old). Request refresh; simulate silence or timeout.",
    },
    {
        "facility_id": "SIM-B",
        "name": "SIM-B – West Trauma Centre",
        "area": "West Corridor (Fictional Test Zone)",
        "latitude": 17.4120,
        "longitude": 78.4150,
        "permanent_capabilities": ["Trauma OT", "ICU", "CT Scan", "Ventilator", "Blood Bank"],
        "initial_age_seconds": 20,  # Fresh snapshot
        "initial_resources": {
            "ICU": "4 available",
            "Trauma OT": "Ready",
            "CT Scan": "Available",
            "Blood Bank": "Available",
        },
        "scripted_role": "Fresh test capacity. Accept, report limitations, or withdraw in an injected case.",
    },
    {
        "facility_id": "SIM-C",
        "name": "SIM-C – Central Medical Centre",
        "area": "Central Corridor (Fictional Test Zone)",
        "latitude": 17.3920,
        "longitude": 78.4720,
        "permanent_capabilities": ["Trauma OT", "ICU", "CT Scan", "Ventilator", "Blood Bank", "Cath Lab"],
        "initial_age_seconds": 25,  # Fresh snapshot
        "initial_resources": {
            "ICU": "6 available",
            "Trauma OT": "Ready",
            "CT Scan": "Available",
            "Blood Bank": "Available",
            "Cath Lab": "On standby",
        },
        "scripted_role": "Fresh fictional alternative. Confirm destination & preparation when authorised.",
    },
]

# Registered test ambulances for the Hyderabad pilot (fictional test fleet).
HYDERABAD_TEST_UNITS: list[dict[str, Any]] = [
    {
        "unit_id": "AMB-HYD-101",
        "vehicle_number": "TS-09-TEST-101",
        "unit_type": "ALS (Advanced Life Support)",
        "zone": "Central Hyderabad",
        "capabilities": ["ALS", "Ventilator", "Defibrillator", "Trauma Kit", "Oxygen"],
        "crew_names": "Kiran (Pilot) · Ananya (EMT)",
        "latitude": 17.4050,
        "longitude": 78.4580,
        "is_simulated": True,
    },
    {
        "unit_id": "AMB-HYD-102",
        "vehicle_number": "TS-09-TEST-102",
        "unit_type": "ALS (Cardiac & Trauma)",
        "zone": "West Hyderabad",
        "capabilities": ["ALS", "Cardiac Monitor", "Ventilator", "Defibrillator", "Trauma Kit"],
        "crew_names": "Mahesh (Pilot) · Priya (EMT)",
        "latitude": 17.4200,
        "longitude": 78.4260,
        "is_simulated": True,
    },
    {
        "unit_id": "AMB-HYD-103",
        "vehicle_number": "TS-09-TEST-103",
        "unit_type": "BLS (Basic Life Support)",
        "zone": "North Hyderabad",
        "capabilities": ["BLS", "Oxygen", "Splints", "First-Aid Kit"],
        "crew_names": "Ravi (Pilot) · Kavya (EMT)",
        "latitude": 17.4380,
        "longitude": 78.4790,
        "is_simulated": True,
    },
]

# Configurable demo timeout parameters (NOT clinical or government standards).
DEMO_CREW_OFFER_TTL_SECONDS = 30
DEMO_HOSPITAL_REQUEST_TTL_SECONDS = 45
DEMO_AVAILABILITY_FRESHNESS_SECONDS = 300
