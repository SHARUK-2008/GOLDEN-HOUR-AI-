"""Core coordination helpers for the PS 22 GoldenHour AI Hyderabad Pilot."""

from __future__ import annotations

import math
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from models import (
    AuditEvent,
    EscalationTask,
    FleetUnit,
    HospitalFacility,
    HospitalResourceState,
    Incident,
    Patient,
    ReadinessRequest,
    Report,
    UnitAssignment,
)
from services.geo_service import compute_distance_km, get_road_route_eta
from services.hyderabad_data import (
    DEMO_AVAILABILITY_FRESHNESS_SECONDS,
    FICTIONAL_SIM_FACILITIES,
    HYDERABAD_PUBLIC_DIRECTORY,
    HYDERABAD_TEST_UNITS,
)
from services.realtime_service import broadcaster

# Adjustable simulation clock offset (seconds) so demos can test 30s/45s/300s expiry instantaneously.
_SIM_CLOCK_OFFSET_SECONDS = 0
_LAST_SWEEP_EPOCH = 0.0
_SNAPSHOT_CACHE: dict[tuple, tuple[float, Any, datetime | None]] = {}
_SNAPSHOT_TTL_SECONDS = 8.0


def invalidate_read_cache() -> None:
    """Clear short-lived read caches immediately on any write/mutation."""
    _SNAPSHOT_CACHE.clear()


def get_cached_response(key: tuple) -> Any | None:
    global _LAST_SWEEP_EPOCH
    entry = _SNAPSHOT_CACHE.get(key)
    if not entry:
        return None
    ts, value, earliest_deadline = entry
    if (time.monotonic() - ts) >= _SNAPSHOT_TTL_SECONDS:
        return None
    if earliest_deadline is not None and sim_now() >= earliest_deadline:
        _SNAPSHOT_CACHE.pop(key, None)
        _LAST_SWEEP_EPOCH = 0.0
        return None
    return value


def set_cached_response(key: tuple, value: Any, earliest_deadline: datetime | None = None) -> None:
    _SNAPSHOT_CACHE[key] = (time.monotonic(), value, earliest_deadline)


def sim_now() -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=_SIM_CLOCK_OFFSET_SECONDS)


def advance_sim_clock(seconds: int) -> datetime:
    global _SIM_CLOCK_OFFSET_SECONDS, _LAST_SWEEP_EPOCH
    _SIM_CLOCK_OFFSET_SECONDS += max(0, int(seconds))
    _LAST_SWEEP_EPOCH = 0.0
    invalidate_read_cache()
    return sim_now()


def reset_sim_clock() -> datetime:
    global _SIM_CLOCK_OFFSET_SECONDS, _LAST_SWEEP_EPOCH
    _SIM_CLOCK_OFFSET_SECONDS = 0
    _LAST_SWEEP_EPOCH = 0.0
    invalidate_read_cache()
    return sim_now()


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_eta_minutes(dist_km: float) -> int:
    return max(4, round((dist_km / 28.0) * 60))


def log_audit(
    db: Session,
    *,
    action: str,
    actor_id: str,
    actor_role: str,
    org_id: str,
    incident_id: str | None = None,
    patient_id: str | None = None,
    previous_state: str | None = None,
    next_state: str | None = None,
    version: int | None = None,
    meta: dict[str, Any] | None = None,
) -> AuditEvent:
    """Append an immutable, PII-minimized audit event."""
    evt = AuditEvent(
        event_id=str(uuid.uuid4()),
        incident_id=incident_id,
        patient_id=patient_id,
        actor_id=actor_id,
        actor_role=actor_role,
        org_id=org_id,
        action=action,
        previous_state=previous_state,
        next_state=next_state,
        version=version,
        meta_json=meta or {},
        created_at=sim_now(),
    )
    db.add(evt)
    # Defer cache invalidation & WebSocket push until AFTER db.commit() succeeds
    # so clients never fetch stale pre-commit state from remote PostgreSQL.
    pending = db.info.setdefault("_pending_ws_events", [])
    pending.append(
        {
            "type": "state_changed",
            "action": action,
            "incident_id": incident_id,
            "patient_id": patient_id,
            "org_id": org_id,
            "facility_id": (meta or {}).get("facility_id") or (meta or {}).get("backup_facility_id"),
            "unit_id": (meta or {}).get("unit_id"),
            "next_state": next_state,
            "broadcast_scope": "all_staff" if action in {"report_received", "offer_expired", "readiness_expired"} else None,
        }
    )
    return evt


@event.listens_for(Session, "after_commit")
def _flush_post_commit_events(session: Session) -> None:
    events = session.info.pop("_pending_ws_events", None)
    if events:
        invalidate_read_cache()
        for ev in events:
            broadcaster.publish_sync(ev)


@event.listens_for(Session, "after_rollback")
def _clear_pending_events_on_rollback(session: Session) -> None:
    session.info.pop("_pending_ws_events", None)


def seed_hyderabad_pilot_data(db: Session, force_reset_sim_resources: bool = False) -> None:
    """Idempotently seed official directory entries (read-only), SIM-A/B/C, and test units in 3 bulk queries."""
    now = sim_now()
    dirty = False

    existing_fac_ids = {row[0] for row in db.query(HospitalFacility.facility_id).all()}
    existing_res: dict[tuple[str, str], HospitalResourceState] = {
        (r.facility_id, r.resource_type): r
        for r in db.query(HospitalResourceState).all()
    }
    existing_units: dict[str, FleetUnit] = {
        u.unit_id: u for u in db.query(FleetUnit).all()
    }

    for entry in HYDERABAD_PUBLIC_DIRECTORY:
        if entry["facility_id"] not in existing_fac_ids:
            dirty = True
            db.add(
                HospitalFacility(
                    facility_id=entry["facility_id"],
                    name=entry["name"],
                    area=entry["area"],
                    latitude=entry["latitude"],
                    longitude=entry["longitude"],
                    is_directory_only=True,
                    is_simulated=False,
                    outbound_enabled=False,
                    entrance_verified=False,
                    published_bed_strength=entry["published_bed_strength"],
                    permanent_capabilities=entry["permanent_capabilities"],
                    directory_source=entry["directory_source"],
                    directory_status=entry["directory_status"],
                    scripted_role=None,
                )
            )

    for sim in FICTIONAL_SIM_FACILITIES:
        if sim["facility_id"] not in existing_fac_ids:
            dirty = True
            db.add(
                HospitalFacility(
                    facility_id=sim["facility_id"],
                    name=sim["name"],
                    area=sim["area"],
                    latitude=sim["latitude"],
                    longitude=sim["longitude"],
                    is_directory_only=False,
                    is_simulated=True,
                    outbound_enabled=True,
                    entrance_verified=True,
                    published_bed_strength=None,
                    permanent_capabilities=sim["permanent_capabilities"],
                    directory_source="FICTIONAL TEST FACILITY (not a real hospital)",
                    directory_status="Simulated test node for CMR Hackfest 4.0",
                    scripted_role=sim["scripted_role"],
                )
            )
        updated_at = now - timedelta(seconds=sim["initial_age_seconds"])
        expires_at = updated_at + timedelta(seconds=DEMO_AVAILABILITY_FRESHNESS_SECONDS)
        for rtype, rval in sim["initial_resources"].items():
            row = existing_res.get((sim["facility_id"], rtype))
            if row is None:
                dirty = True
                db.add(
                    HospitalResourceState(
                        resource_id=str(uuid.uuid4()),
                        facility_id=sim["facility_id"],
                        resource_type=rtype,
                        status_value=rval,
                        verified_by="seed_script",
                        updated_at=updated_at,
                        expires_at=expires_at,
                    )
                )
            elif force_reset_sim_resources:
                dirty = True
                row.status_value = rval
                row.verified_by = "seed_script"
                row.updated_at = updated_at
                row.expires_at = expires_at

    for u in HYDERABAD_TEST_UNITS:
        existing_u = existing_units.get(u["unit_id"])
        if existing_u is None:
            dirty = True
            db.add(
                FleetUnit(
                    unit_id=u["unit_id"],
                    vehicle_number=u["vehicle_number"],
                    unit_type=u["unit_type"],
                    zone=u["zone"],
                    capabilities=u["capabilities"],
                    crew_names=u["crew_names"],
                    latitude=u["latitude"],
                    longitude=u["longitude"],
                    gps_updated_at=now,
                    status="available",
                    trip_stage=None,
                    stoppage_reason=None,
                    is_simulated=True,
                    verified=True,
                )
            )
        elif force_reset_sim_resources:
            dirty = True
            existing_u.status = "available"
            existing_u.trip_stage = None
            existing_u.stoppage_reason = None
            existing_u.gps_updated_at = now
    if dirty:
        db.commit()


def sweep_expired_offers_and_requests(db: Session, *, force: bool = False) -> dict[str, int]:
    """Server-side expiry check for crew offers (30s demo) and hospital requests (45s demo)."""
    global _LAST_SWEEP_EPOCH
    epoch = time.monotonic()
    if not force and (epoch - _LAST_SWEEP_EPOCH) < 5.0:
        return {"expired_offers": 0, "expired_requests": 0}
    _LAST_SWEEP_EPOCH = epoch
    now = sim_now()
    expired_offers = 0
    expired_requests = 0

    for offer in db.query(UnitAssignment).filter(UnitAssignment.offer_status == "offered").all():
        exp = ensure_utc(offer.expires_at)
        if exp and now >= exp:
            prev = offer.offer_status
            offer.offer_status = "expired"
            offer.responded_at = now
            unit = db.query(FleetUnit).filter(FleetUnit.unit_id == offer.unit_id).first()
            if unit and unit.status == "reserved":
                unit.status = "available"
            db.add(
                EscalationTask(
                    task_id=str(uuid.uuid4()),
                    incident_id=offer.incident_id,
                    task_type="crew_offer_timeout",
                    owner="dispatcher",
                    status="open",
                    attempted_channel="crew_app_offer",
                    backup_action=f"Re-offer another eligible unit (unit {offer.unit_id} timed out)",
                    notes=f"Demo timer expired after offer v{offer.version}.",
                    due_at=now,
                    created_at=now,
                )
            )
            log_audit(
                db,
                action="offer_expired",
                actor_id="SYSTEM",
                actor_role="system",
                org_id="CMD-HYD",
                incident_id=offer.incident_id,
                previous_state=prev,
                next_state="expired",
                version=offer.version,
                meta={"unit_id": offer.unit_id},
            )
            expired_offers += 1

    for req in db.query(ReadinessRequest).filter(ReadinessRequest.status.in_(["pending", "reconfirm_pending"])).all():
        dl = ensure_utc(req.deadline_at)
        if dl and now >= dl:
            prev = req.status
            req.status = "expired"
            req.responded_at = now
            is_backup = req.request_kind == "warm_backup"
            req.reason = (
                "Warm backup standby expired — NOT a reserved bed. Search for another backup."
                if is_backup
                else "No authenticated reply before deadline (demo timer)."
            )
            db.add(
                EscalationTask(
                    task_id=str(uuid.uuid4()),
                    incident_id=req.incident_id,
                    patient_id=req.patient_id,
                    task_type="warm_backup_timeout" if is_backup else "hospital_reply_timeout",
                    owner="coordinator",
                    status="open",
                    attempted_channel="warm_backup_standby" if is_backup else "hospital_portal_request",
                    backup_action=(
                        f"Warm backup {req.facility_id} timed out — search for another suitable backup."
                        if is_backup
                        else f"Escalate or query another eligible facility ({req.facility_id} silent)"
                    ),
                    notes=f"{req.request_kind} request for patient {req.patient_id} v{req.needs_version} stayed unresolved.",
                    due_at=now,
                    created_at=now,
                )
            )
            log_audit(
                db,
                action="warm_backup_expired" if is_backup else "readiness_expired",
                actor_id="SYSTEM",
                actor_role="system",
                org_id="CMD-HYD",
                incident_id=req.incident_id,
                patient_id=req.patient_id,
                previous_state=prev,
                next_state="expired",
                version=req.version,
                meta={"facility_id": req.facility_id, "request_kind": req.request_kind},
            )
            expired_requests += 1

    if expired_offers or expired_requests:
        db.commit()
    return {"expired_offers": expired_offers, "expired_requests": expired_requests}


def find_related_reports(
    db: Session,
    incident: Incident,
    *,
    other_incidents: list[Incident] | None = None,
) -> list[dict[str, Any]]:
    """Rank potentially related reports from other incidents without auto-merging or averaging GPS."""
    if incident.latitude is None or incident.longitude is None:
        return []
    candidates: list[dict[str, Any]] = []
    pool = (
        [o for o in other_incidents if o.incident_id != incident.incident_id and o.status == "open"]
        if other_incidents is not None
        else db.query(Incident).filter(Incident.incident_id != incident.incident_id, Incident.status == "open").all()
    )
    for other in pool:
        if other.latitude is None or other.longitude is None:
            continue
        dt_min = abs((ensure_utc(other.created_at) - ensure_utc(incident.created_at)).total_seconds()) / 60.0
        dist_km = haversine_km(incident.latitude, incident.longitude, other.latitude, other.longitude)
        if dt_min > 45 or dist_km > 2.0:
            continue
        type_match = other.reported_type == incident.reported_type and incident.reported_type != "unclassified"
        landmark_match = bool(
            incident.landmark
            and other.landmark
            and incident.landmark.lower() == other.landmark.lower()
        )
        score = round(max(0.0, 1.0 - dist_km / 2.0) * 0.55 + max(0.0, 1.0 - dt_min / 45.0) * 0.25 + (0.2 if type_match else 0.0), 2)
        if score >= 0.45:
            candidates.append(
                {
                    "incident_id": other.incident_id,
                    "title": other.title,
                    "distance_km": round(dist_km, 2),
                    "minutes_apart": round(dt_min, 1),
                    "same_type": type_match,
                    "same_landmark": landmark_match,
                    "similarity_score": score,
                    "carriageway": other.carriageway,
                    "reason": f"{round(dist_km * 1000)} m away · {round(dt_min)} min apart" + (" · same landmark" if landmark_match else ""),
                }
            )
    candidates.sort(key=lambda c: c["similarity_score"], reverse=True)
    return candidates


def evaluate_hospital_comparison(
    db: Session,
    patient: Patient,
    lat: float | None,
    lng: float | None,
    *,
    facilities: list[HospitalFacility] | None = None,
    resources_by_fac: dict[str, list[HospitalResourceState]] | None = None,
    latest_req_by_pat_fac: dict[tuple[str, str], ReadinessRequest] | None = None,
) -> list[dict[str, Any]]:
    """Compare fictional SIM facilities across 4 separate layers (never hides missing essential need)."""
    now = sim_now()
    essential = list(patient.required_capabilities or [])
    desirable = list(patient.desirable_capabilities or [])
    results: list[dict[str, Any]] = []

    if facilities is None:
        facilities = (
            db.query(HospitalFacility)
            .filter(HospitalFacility.is_simulated.is_(True))
            .order_by(HospitalFacility.facility_id)
            .all()
        )
    if resources_by_fac is None:
        resources_by_fac = {}
        for r in db.query(HospitalResourceState).all():
            resources_by_fac.setdefault(r.facility_id, []).append(r)
    if latest_req_by_pat_fac is None:
        latest_req_by_pat_fac = {}
        for rq in (
            db.query(ReadinessRequest)
            .filter(ReadinessRequest.patient_id == patient.patient_id)
            .order_by(ReadinessRequest.created_at.desc())
            .all()
        ):
            latest_req_by_pat_fac.setdefault((rq.patient_id, rq.facility_id), rq)

    # Prefetch OSRM routes across facilities in parallel when incident coordinates exist.
    route_by_fac: dict[str, dict[str, Any]] = {}
    if lat is not None and lng is not None and facilities:
        if len(facilities) > 1:
            with ThreadPoolExecutor(max_workers=min(3, len(facilities))) as pool:
                futs = {
                    fac.facility_id: pool.submit(get_road_route_eta, lat, lng, fac.latitude, fac.longitude)
                    for fac in facilities
                }
                for fid, fut in futs.items():
                    route_by_fac[fid] = fut.result()
        else:
            f0 = facilities[0]
            route_by_fac[f0.facility_id] = get_road_route_eta(lat, lng, f0.latitude, f0.longitude)

    for fac in facilities:
        res_rows = resources_by_fac.get(fac.facility_id, [])
        res_map: dict[str, dict[str, Any]] = {}
        max_age = 0
        any_expired = False
        for r in res_rows:
            age_s = max(0, int((now - ensure_utc(r.updated_at)).total_seconds()))
            expired = now > ensure_utc(r.expires_at)
            max_age = max(max_age, age_s)
            if expired:
                any_expired = True
            res_map[r.resource_type] = {
                "value": "Unknown (expired)" if expired else r.status_value,
                "raw_value": r.status_value,
                "expired": expired,
                "age_seconds": age_s,
                "verified_by": r.verified_by,
                "updated_at": ensure_utc(r.updated_at).isoformat(),
                "expires_at": ensure_utc(r.expires_at).isoformat(),
            }

        req_row = latest_req_by_pat_fac.get((patient.patient_id, fac.facility_id))

        # Evaluate essential needs strictly: confirmed mismatch excluded; expired = Unknown.
        missing_confirmed: list[str] = []
        unknown_essential: list[str] = []
        for need in essential:
            if need not in (fac.permanent_capabilities or []):
                missing_confirmed.append(f"{need} (not offered)")
            elif req_row and req_row.status == "limited" and need in (req_row.constraints or []):
                missing_confirmed.append(f"{need} (excluded by facility reply)")
            elif need in res_map and res_map[need]["expired"]:
                unknown_essential.append(f"{need} (expired {res_map[need]['age_seconds']}s ago)")
            elif need in res_map and "unavailable" in res_map[need]["raw_value"].lower():
                missing_confirmed.append(f"{need} (marked unavailable)")
            elif need not in res_map:
                unknown_essential.append(f"{need} (no shift report)")

        route = route_by_fac.get(fac.facility_id)
        if route is not None:
            dist_km = route["distance_km"]
            eta_min = route["eta_minutes"]
            routing_source = route["routing_source"]
        else:
            dist_km = None
            eta_min = None
            routing_source = "unavailable"

        if missing_confirmed:
            fit_status = "excluded_mismatch"
        elif req_row and req_row.status == "accepted" and req_row.needs_version == patient.needs_version and not any_expired:
            fit_status = "confirmed_match"
        elif unknown_essential or any_expired:
            fit_status = "verification_needed"
        else:
            fit_status = "eligible_unconfirmed"

        results.append(
            {
                "facility_id": fac.facility_id,
                "name": fac.name,
                "area": fac.area,
                "latitude": fac.latitude,
                "longitude": fac.longitude,
                "is_simulated": True,
                "scripted_role": fac.scripted_role,
                "distance_km": dist_km,
                "eta_minutes": eta_min,
                "routing_source": routing_source,
                "max_update_age_seconds": max_age,
                "any_expired": any_expired,
                "fit_status": fit_status,
                "missing_confirmed_essential": missing_confirmed,
                "unknown_essential": unknown_essential,
                "desirable_capabilities": [d for d in desirable if d in (fac.permanent_capabilities or [])],
                "resources": res_map,
                "active_request": (
                    {
                        "request_id": req_row.request_id,
                        "request_kind": req_row.request_kind,
                        "status": req_row.status,
                        "needs_version": req_row.needs_version,
                        "is_stale_needs": req_row.needs_version != patient.needs_version,
                        "reason": req_row.reason,
                        "constraints": req_row.constraints,
                        "preparation_state": req_row.preparation_state,
                        "prep_owner": req_row.prep_owner,
                        "deadline_at": ensure_utc(req_row.deadline_at).isoformat(),
                    }
                    if req_row
                    else None
                ),
            }
        )

    order = {"confirmed_match": 0, "eligible_unconfirmed": 1, "verification_needed": 2, "excluded_mismatch": 3}
    results.sort(key=lambda r: (order.get(r["fit_status"], 9), r["eta_minutes"] if r["eta_minutes"] is not None else 999))
    return results


def serialize_report_public_status(db: Session, report: Report) -> dict[str, Any]:
    """Narrow bystander-facing status view — NEVER exposes destination, vitals, or hospital notes."""
    inc = db.query(Incident).filter(Incident.incident_id == report.incident_id).first()
    offer = (
        db.query(UnitAssignment)
        .filter(
            UnitAssignment.incident_id == report.incident_id,
            UnitAssignment.offer_status.in_(["offered", "accepted", "completed"]),
        )
        .order_by(UnitAssignment.created_at.desc())
        .first()
    )
    stage = "received"
    if offer:
        if offer.offer_status == "offered":
            stage = "under_review"
        elif offer.offer_status == "accepted":
            stage = offer.trip_stage or "crew_confirmed"
            if stage in {"transporting", "at_hospital"}:
                stage = "at_scene_complete"
        elif offer.offer_status == "completed":
            stage = "scene_response_complete"
    elif inc and inc.owner_user_id:
        stage = "under_review"

    return {
        "report_id": report.report_id,
        "client_event_id": report.client_event_id,
        "stage": stage,
        "stage_label": {
            "received": "Received by test network",
            "under_review": "Under dispatcher review",
            "crew_confirmed": "Crew confirmed",
            "en_route": "Ambulance on the way",
            "at_scene": "Ambulance at scene",
            "patient_onboard": "Ambulance at scene",
            "at_scene_complete": "Scene response complete",
            "scene_response_complete": "Scene response complete",
        }.get(stage, "Received"),
        "last_update": ensure_utc(inc.updated_at if inc else report.received_at).isoformat(),
        "test_network": True,
        "privacy_note": "Witness view excludes hospital destination, vitals, and clinical notes.",
    }
