"""v2 PS 22 Coordination Router — Shared Case, Atomic Offers, Readiness & Handover.

Implements the complete 21-page Hyderabad pilot specification alongside the
existing legacy endpoints (which remain available for backward compatibility).
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import (
    AuditEvent,
    EscalationTask,
    FamilyShareLink,
    FleetUnit,
    HandoverRecord,
    HospitalFacility,
    HospitalResourceState,
    Incident,
    NotificationLog,
    Patient,
    PatientObservation,
    ReadinessRequest,
    Report,
    UnitAssignment,
)
from services.auth_service import (
    authenticate_demo_user,
    get_current_staff,
    hash_opaque_token,
    issue_family_token,
    issue_public_status_token,
    list_demo_accounts_public,
    require_roles,
    verify_token,
)
from services.coordination_service import (
    advance_sim_clock,
    ensure_utc,
    estimate_eta_minutes,
    evaluate_hospital_comparison,
    find_related_reports,
    get_cached_response,
    haversine_km,
    invalidate_read_cache,
    log_audit,
    reset_sim_clock,
    seed_hyderabad_pilot_data,
    serialize_report_public_status,
    set_cached_response,
    sim_now,
    sweep_expired_offers_and_requests,
)
from services.ai_service import extract_editable_fields, transcribe_audio
from services.crypto_service import encrypt_pii
from services.first_aid_service import export_offline_bundle, get_first_aid_guidance
from services.geo_service import get_geo_backend_name
from services.hyderabad_data import (
    DEMO_AVAILABILITY_FRESHNESS_SECONDS,
    DEMO_CREW_OFFER_TTL_SECONDS,
    DEMO_HOSPITAL_REQUEST_TTL_SECONDS,
)
from services.news2_service import calculate_india_news2, parse_vitals_from_text
from services.realtime_service import broadcaster
from services.safety_gate import detect_medication_alert, evaluate_safety_gate, extract_uncertain_fields

router = APIRouter(tags=["PS 22 Hyderabad Coordination"])


# ─────────────────────────────────────────────────────────────────────────────
# Request Schemas
# ─────────────────────────────────────────────────────────────────────────────

class LoginPayload(BaseModel):
    username: str = Field(..., min_length=1)
    pin: str = Field(..., min_length=1)


class CreateReportPayload(BaseModel):
    client_event_id: str = Field(..., min_length=3, max_length=120)
    source: Literal["app_sos", "phone_manual", "auto_crash_unverified"] = "app_sos"
    language: Literal["en", "ta", "te", "hi"] = "en"
    raw_transcript: str = ""
    edited_transcript: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    accuracy_m: float | None = Field(default=None, ge=0.0)
    patient_at_caller_pin: bool | None = True
    patient_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    patient_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    landmark: str | None = Field(default=None, max_length=200)
    carriageway: str | None = Field(default=None, max_length=80)
    travel_direction: str | None = Field(default=None, max_length=80)
    victim_count_reported: int | None = Field(default=None, ge=1, le=50)
    callback_number: str | None = Field(default=None, max_length=40)
    source_time: str | None = None
    area: str | None = None


class FollowUpPayload(BaseModel):
    field: str
    value: str
    token: str | None = None


class LocationUpdatePayload(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy_m: float | None = None
    landmark: str | None = None
    carriageway: str | None = None
    travel_direction: str | None = None
    token: str | None = None


class LinkReportsPayload(BaseModel):
    action: Literal["link", "separate", "undo"]
    target_incident_id: str | None = None
    report_id: str | None = None
    reason: str = ""


class AddPatientPayload(BaseModel):
    alias: str = Field(..., min_length=1, max_length=80)
    required_capabilities: list[str] = Field(default_factory=lambda: ["ICU"])
    desirable_capabilities: list[str] = Field(default_factory=list)
    verified_priority: Literal["low", "medium", "high", "critical", "unverified"] = "high"


class CreateAssignmentPayload(BaseModel):
    incident_id: str
    unit_id: str
    ttl_seconds: int = Field(default=DEMO_CREW_OFFER_TTL_SECONDS, ge=5, le=600)


class AssignmentReplyPayload(BaseModel):
    decision: Literal["accept", "decline"]
    version: int = Field(..., ge=1)
    reason: str = ""


class AssignmentProgressPayload(BaseModel):
    stage: Literal["en_route", "at_scene", "patient_onboard", "transporting", "at_hospital", "crew_ready"]
    stoppage_reason: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class ObservationPayload(BaseModel):
    client_obs_id: str | None = None
    source: Literal["reported", "emt_verified"] = "emt_verified"
    systolic_bp: int | None = Field(default=None, ge=40, le=280)
    spo2: int | None = Field(default=None, ge=40, le=100)
    heart_rate: int | None = Field(default=None, ge=20, le=250)
    resp_rate: int | None = Field(default=None, ge=4, le=60)
    temp_c: float | None = Field(default=None, ge=30.0, le=45.0)
    consciousness: Literal["Alert", "Voice", "Pain", "Unresponsive", "Unknown"] = "Unknown"
    context_flags: list[str] = Field(default_factory=list)
    interventions: str | None = None
    notes: str | None = None
    required_capabilities: list[str] | None = None
    measured_at: str | None = None


class ResourcePatchPayload(BaseModel):
    resource_type: str
    status_value: str
    freshness_seconds: int = Field(default=DEMO_AVAILABILITY_FRESHNESS_SECONDS, ge=1, le=3600)


class CreateReadinessPayload(BaseModel):
    patient_id: str
    facility_ids: list[str] = Field(..., min_length=1, max_length=3)
    ttl_seconds: int = Field(default=DEMO_HOSPITAL_REQUEST_TTL_SECONDS, ge=5, le=600)


class ReadinessReplyPayload(BaseModel):
    decision: Literal["accepted", "limited", "declined", "need_info", "withdrawn"]
    reason: str = ""
    constraints: list[str] = Field(default_factory=list)
    needs_version: int | None = None


class PreparationPayload(BaseModel):
    preparation_state: Literal["not_started", "preparing", "ready", "withdrawn"]
    prep_owner: str = ""
    reason: str = ""


class DestinationConfirmPayload(BaseModel):
    facility_id: str
    reason: str = ""
    voice_only_origin: bool = False  # Tests T09: forged/voice-only cannot confirm destination!
    send_warm_backup: bool = True    # Item 4: auto-offer 1 warm backup for critical cases (never a reserved bed!)


class WarmBackupRequestPayload(BaseModel):
    facility_id: str | None = None
    ttl_seconds: int = Field(default=DEMO_HOSPITAL_REQUEST_TTL_SECONDS, ge=5, le=600)


class ExtractAiPayload(BaseModel):
    text: str = ""
    language: Literal["en", "ta", "te", "hi"] = "te"


class ResetDemoPayload(BaseModel):
    seed_sample: bool = True


class ParseVitalsTextPayload(BaseModel):
    text: str = Field(..., min_length=1)


class SimulateCallPayload(BaseModel):
    outcome: Literal["answered", "busy", "no_answer", "failed"] = "no_answer"


class HandoverSendPayload(BaseModel):
    arrival_now: bool = True


class HandoverAckPayload(BaseModel):
    receiving_clinician: str = Field(..., min_length=2, max_length=80)
    verbal_fallback: bool = False


class TaskActionPayload(BaseModel):
    notes: str = ""


class FamilyLinkPayload(BaseModel):
    incident_id: str
    recipient_label: str = Field(..., min_length=1, max_length=100)
    verified_contact: str = Field(..., min_length=5, max_length=64)
    ttl_minutes: int = Field(default=120, ge=5, le=1440)


class DeliveryStatusPayload(BaseModel):
    delivery_status: Literal["queued", "sent", "delivered", "failed", "unknown"]
    detail: str = ""


class AdvanceClockPayload(BaseModel):
    seconds: int = Field(..., ge=1, le=3600)


class InjectScenarioPayload(BaseModel):
    scenario: Literal[
        "sim_b_limited",
        "withdraw_midtrip",
        "sim_a_stale",
        "voice_spoof_block",
        "delivery_outage",
    ]
    patient_id: str | None = None
    facility_id: str | None = None
    incident_id: str | None = None


# ─────────────────────────────────────────────────────────────────────────────
# Auth & Offline KB
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/kb/offline-bundle", tags=["Safety & KB"])
def get_offline_kb_bundle() -> dict[str, Any]:
    """Export versioned, review-tagged KB bundle for Flutter offline cache."""
    return export_offline_bundle()


@router.get("/auth/demo-accounts", tags=["Auth"])
def get_demo_accounts() -> dict[str, Any]:
    return {"test_network": True, "accounts": list_demo_accounts_public()}


@router.post("/auth/login", tags=["Auth"])
def login(payload: LoginPayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    res = authenticate_demo_user(payload.username, payload.pin)
    u = res["user"]
    log_audit(
        db,
        action="staff_login",
        actor_id=u["sub"],
        actor_role=u["role"],
        org_id=u["org_id"],
    )
    db.commit()
    return res


@router.get("/auth/me", tags=["Auth"])
def me(user: dict[str, Any] = Depends(get_current_staff)) -> dict[str, Any]:
    return {"user": user, "test_network": True}


# ─────────────────────────────────────────────────────────────────────────────
# Reports (B1–B4 + D1 Manual Phone Intake)
# ─────────────────────────────────────────────────────────────────────────────

def _extract_basic_type(text: str, category: str) -> str:
    lower = (text or "").lower()
    if any(k in lower for k in ("crash", "accident", "bike", "car", "bus", "collision", "road")):
        return "road_accident"
    if category == "cardiac_arrest":
        return "cardiac_or_breathing"
    if category in {"bleeding", "burns", "choking", "fracture"}:
        return category
    return "unclassified"


def _create_report_internal(db: Session, payload: CreateReportPayload, actor: dict[str, Any] | None) -> dict[str, Any]:
    # Idempotency check (T08): duplicate client_event_id returns existing report without duplicating!
    existing = db.query(Report).filter(Report.client_event_id == payload.client_event_id).first()
    if existing is not None:
        inc = db.query(Incident).filter(Incident.incident_id == existing.incident_id).first()
        first_aid = get_first_aid_guidance(
            inc.reported_type if inc else "general_emergency",
            existing.raw_transcript,
            language=existing.language,
        )
        gate = evaluate_safety_gate(raw_text=existing.raw_transcript, proposed_severity="medium")
        return {
            "idempotent_replay": True,
            "report_id": existing.report_id,
            "client_event_id": existing.client_event_id,
            "incident_id": existing.incident_id,
            "status": "received",
            "public_status_token": issue_public_status_token(existing.report_id, existing.incident_id),
            "first_aid": first_aid,
            "safety_gate": gate,
            "server_received_at": ensure_utc(existing.received_at).isoformat(),
            "test_network": True,
        }

    now = sim_now()
    text = (payload.edited_transcript or payload.raw_transcript or "").strip()
    vitals = parse_vitals_from_text(text)
    news2 = calculate_india_news2(**{k: vitals[k] for k in ("resp_rate", "spo2", "temp_c", "systolic_bp", "heart_rate", "consciousness")}) if vitals["vitals_extracted"] > 0 else None
    first_aid = get_first_aid_guidance("emergency", text, language=payload.language)
    proposed_sev = "high" if first_aid["category"] in {"cardiac_arrest", "choking", "bleeding"} else "medium"
    gate = evaluate_safety_gate(
        raw_text=text,
        proposed_severity=proposed_sev,
        news2_score=news2["news2_score"] if news2 else None,
        systolic_bp=vitals["systolic_bp"],
    )
    rep_type = _extract_basic_type(text, first_aid["category"])
    uncertain = extract_uncertain_fields(text)

    lat = payload.patient_lat if (payload.patient_at_caller_pin is False and payload.patient_lat is not None) else payload.latitude
    lng = payload.patient_lng if (payload.patient_at_caller_pin is False and payload.patient_lng is not None) else payload.longitude

    missing: list[str] = []
    if lat is None or lng is None:
        missing.append("location_needed")
    if not text:
        missing.append("description_needed")
    if payload.victim_count_reported is None:
        missing.append("victim_count_unknown")

    loc_conf = "unknown" if (lat is None or lng is None) else ("high" if (payload.accuracy_m or 999) <= 30 else "approximate")

    inc_id = f"INC-{str(uuid.uuid4())[:8].upper()}"
    rep_id = f"REP-{str(uuid.uuid4())[:8].upper()}"
    title_hint = (text[:64] + "...") if len(text) > 64 else (text or "SOS — details needed")

    inc = Incident(
        incident_id=inc_id,
        title=title_hint,
        area=payload.area or payload.landmark or ("Location pending" if lat is None else "Hyderabad Test Corridor"),
        landmark=payload.landmark,
        carriageway=payload.carriageway,
        travel_direction=payload.travel_direction,
        latitude=lat,
        longitude=lng,
        accuracy_m=payload.accuracy_m,
        location_confidence=loc_conf,
        reported_type=rep_type,
        verified_priority="unverified",
        victim_count_reported=payload.victim_count_reported,
        status="open",
        safety_verdict=gate["verdict"],
        medication_alert=gate["medication_alert"],
        missing_fields=missing,
        version=1,
        created_at=now,
        updated_at=now,
    )
    db.add(inc)

    pub_token = issue_public_status_token(rep_id, inc_id)
    src_time = None
    if payload.source_time:
        try:
            src_time = datetime.fromisoformat(payload.source_time.replace("Z", "+00:00"))
        except ValueError:
            src_time = None

    rep = Report(
        report_id=rep_id,
        client_event_id=payload.client_event_id,
        incident_id=inc_id,
        original_incident_id=inc_id,
        source=payload.source,
        language=payload.language,
        raw_transcript=payload.raw_transcript,
        edited_transcript=payload.edited_transcript,
        extracted_json={
            "reported_type": rep_type,
            "first_aid_category": first_aid["category"],
            "suggested_severity": gate["enforced_severity"],
            "vitals_detected": vitals,
        },
        uncertain_fields=uncertain,
        caller_lat=payload.latitude,
        caller_lng=payload.longitude,
        patient_lat=payload.patient_lat,
        patient_lng=payload.patient_lng,
        patient_at_caller_pin=payload.patient_at_caller_pin,
        accuracy_m=payload.accuracy_m,
        callback_number=encrypt_pii(payload.callback_number),
        status_token_hash=hash_opaque_token(pub_token),
        received_at=now,
        source_time=src_time or now,
    )
    db.add(rep)

    # Create provisional patient slot(s) conservatively (1 slot minimum; operator confirms multi-patient!).
    n_slots = min(payload.victim_count_reported or 1, 5)
    for idx in range(1, n_slots + 1):
        req_caps = ["ICU"]
        if first_aid["category"] in {"cardiac_arrest", "choking"}:
            req_caps.extend(["Ventilator", "Trauma OT"])
        elif first_aid["category"] == "bleeding":
            req_caps.extend(["Blood Bank", "Trauma OT"])
        if news2 and news2["suggested_capabilities"]:
            req_caps.extend(news2["suggested_capabilities"])
        db.add(
            Patient(
                patient_id=f"PAT-{str(uuid.uuid4())[:6].upper()}",
                incident_id=inc_id,
                alias=f"Patient {idx} ({inc_id[-4:]})",
                verified_priority=gate["enforced_severity"],
                required_capabilities=sorted(set(req_caps)),
                desirable_capabilities=["CT Scan"],
                needs_version=1,
                medication_alert=gate["medication_alert"],
                status="open",
                latest_news2_score=news2["news2_score"] if news2 else None,
                latest_news2_label=news2["risk_label"] if news2 else None,
                latest_obs_at=now if news2 else None,
                created_at=now,
            )
        )

    if gate["human_review_needed"] or "location_needed" in missing or payload.source == "auto_crash_unverified":
        db.add(
            EscalationTask(
                task_id=str(uuid.uuid4()),
                incident_id=inc_id,
                task_type="human_intake_review",
                owner="dispatcher",
                status="open",
                attempted_channel=payload.source,
                backup_action="Verify location, victim count & priority manually (never AI-demote)",
                notes=f"Safety gate: {gate['verdict']}. Missing: {', '.join(missing) or 'none'}.",
                due_at=now + timedelta(seconds=60),
                created_at=now,
            )
        )

    log_audit(
        db,
        action="report_received",
        actor_id=actor["sub"] if actor else "PUBLIC_CALLER",
        actor_role=actor["role"] if actor else "public",
        org_id=actor["org_id"] if actor else "PUBLIC",
        incident_id=inc_id,
        previous_state=None,
        next_state="open",
        version=1,
        meta={"source": payload.source, "client_event_id": payload.client_event_id, "safety_verdict": gate["verdict"]},
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return _create_report_internal(db, payload, actor)

    return {
        "idempotent_replay": False,
        "report_id": rep_id,
        "client_event_id": payload.client_event_id,
        "incident_id": inc_id,
        "status": "received",
        "public_status_token": pub_token,
        "first_aid": first_aid,
        "safety_gate": gate,
        "missing_fields": missing,
        "uncertain_fields": uncertain,
        "server_received_at": now.isoformat(),
        "test_network": True,
        "notice": "TEST NETWORK — not linked to official 108/112 dispatch.",
    }


@router.post("/reports/extract-ai", tags=["Public SOS & Intake"])
def extract_report_fields_ai(payload: ExtractAiPayload) -> dict[str, Any]:
    """Turn Telugu-English, Hindi, Tamil, or English text into editable fields.

    Falls back deterministically when AI is slow or unconfigured. Never returns
    diagnoses or invented first-aid advice.
    """
    return extract_editable_fields(payload.text, payload.language)


@router.post("/reports/transcribe", tags=["Public SOS & Intake"])
async def transcribe_and_extract_ai(
    audio: UploadFile = File(...),
    language: Literal["en", "ta", "te", "hi"] = Form("te"),
) -> dict[str, Any]:
    """Transcribe speech audio (Whisper -> Gemini fallback) into editable intake fields."""
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Audio file is empty.")
    try:
        transcript = transcribe_audio(raw, filename=audio.filename or "report.m4a", language=language)
    except Exception as exc:
        return {
            "raw_transcript": "",
            "transcription_error": f"AI transcription unavailable ({exc}). Use manual entry.",
            **extract_editable_fields("", language),
        }
    return {
        "raw_transcript": transcript,
        **extract_editable_fields(transcript, language),
    }


@router.post("/reports", status_code=status.HTTP_201_CREATED, tags=["Public SOS & Intake"])
def create_public_report(payload: CreateReportPayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Create an idempotent public test SOS report (no sign-in, GPS, or mic required)."""
    return _create_report_internal(db, payload, actor=None)


@router.post("/reports/phone-manual", status_code=status.HTTP_201_CREATED, tags=["Public SOS & Intake"])
def create_manual_phone_report(
    payload: CreateReportPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Create a manual phone-call report when AI/ASR is unavailable or caller has no app."""
    payload.source = "phone_manual"
    return _create_report_internal(db, payload, actor=user)


@router.get("/reports/{report_id}/public-status", tags=["Public SOS & Intake"])
def get_public_report_status(
    report_id: str,
    token: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Narrow witness tracking view — rejects access to clinical notes, vitals, or destination."""
    claims = verify_token(token)
    if claims.get("scope") != "public_status" or claims.get("report_id") != report_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token not valid for this report.")
    rep = db.query(Report).filter(Report.report_id == report_id).first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    sweep_expired_offers_and_requests(db)
    return serialize_report_public_status(db, rep)


@router.post("/reports/{report_id}/followup", tags=["Public SOS & Intake"])
def submit_followup(report_id: str, payload: FollowUpPayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Closed-loop 1-tap follow-up answer updating triage severity without losing history."""
    if not payload.token:
        raise HTTPException(status_code=401, detail="Status token required.")
    claims = verify_token(payload.token)
    if claims.get("scope") != "public_status" or claims.get("report_id") != report_id:
        raise HTTPException(status_code=403, detail="Unauthorized for this report.")
    rep = db.query(Report).filter(Report.report_id == report_id).first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    inc = db.query(Incident).filter(Incident.incident_id == rep.incident_id).first()
    now = sim_now()
    if payload.field == "breathing_and_consciousness" and payload.value in {"not_breathing", "unresponsive"}:
        inc.safety_verdict = "ESCALATE"
        inc.verified_priority = "critical"
        for p in db.query(Patient).filter(Patient.incident_id == inc.incident_id).all():
            p.verified_priority = "critical"
            caps = set(p.required_capabilities or [])
            caps.update({"ICU", "Ventilator"})
            p.required_capabilities = sorted(caps)
            p.needs_version += 1
    elif payload.field == "victim_count":
        cnt = 3 if payload.value == "3_plus" else int(payload.value) if payload.value.isdigit() else 1
        inc.victim_count_reported = cnt
        inc.missing_fields = [m for m in (inc.missing_fields or []) if m != "victim_count_unknown"]
    inc.updated_at = now
    inc.version += 1
    rep.raw_transcript = (rep.raw_transcript + f" [follow-up {payload.field}={payload.value}]").strip()
    log_audit(
        db,
        action="followup_answered",
        actor_id="PUBLIC_CALLER",
        actor_role="public",
        org_id="PUBLIC",
        incident_id=inc.incident_id,
        version=inc.version,
        meta={"field": payload.field, "value": payload.value},
    )
    db.commit()
    return {
        "ok": True,
        "incident_id": inc.incident_id,
        "updated_priority": inc.verified_priority,
        "first_aid": get_first_aid_guidance(inc.reported_type, rep.raw_transcript, language=rep.language),
    }


@router.patch("/reports/{report_id}/location", tags=["Public SOS & Intake"])
def correct_report_location(report_id: str, payload: LocationUpdatePayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not payload.token:
        raise HTTPException(status_code=401, detail="Status token required.")
    claims = verify_token(payload.token)
    if claims.get("scope") != "public_status" or claims.get("report_id") != report_id:
        raise HTTPException(status_code=403, detail="Unauthorized.")
    rep = db.query(Report).filter(Report.report_id == report_id).first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    inc = db.query(Incident).filter(Incident.incident_id == rep.incident_id).first()
    rep.patient_lat = payload.latitude
    rep.patient_lng = payload.longitude
    inc.latitude = payload.latitude
    inc.longitude = payload.longitude
    inc.accuracy_m = payload.accuracy_m
    inc.location_confidence = "caller_corrected"
    if payload.landmark:
        inc.landmark = payload.landmark
    if payload.carriageway:
        inc.carriageway = payload.carriageway
    if payload.travel_direction:
        inc.travel_direction = payload.travel_direction
    inc.missing_fields = [m for m in (inc.missing_fields or []) if m != "location_needed"]
    inc.version += 1
    inc.updated_at = sim_now()
    log_audit(
        db,
        action="location_corrected",
        actor_id="PUBLIC_CALLER",
        actor_role="public",
        org_id="PUBLIC",
        incident_id=inc.incident_id,
        version=inc.version,
    )
    db.commit()
    return {"ok": True, "incident_id": inc.incident_id, "location_confidence": inc.location_confidence}


# ─────────────────────────────────────────────────────────────────────────────
# Incidents & Verification (D1–D2)
# ─────────────────────────────────────────────────────────────────────────────

def _earliest_deadline_from_payload(incidents_payload: list[dict[str, Any]]) -> datetime | None:
    earliest: datetime | None = None
    for inc in incidents_payload:
        for a in inc.get("assignments", []):
            if a.get("offer_status") == "offered" and a.get("expires_at"):
                dt = ensure_utc(datetime.fromisoformat(a["expires_at"]))
                if earliest is None or dt < earliest:
                    earliest = dt
        for r in inc.get("readiness_requests", []):
            if r.get("status") in {"pending", "reconfirm_pending"} and r.get("deadline_at"):
                dt = ensure_utc(datetime.fromisoformat(r["deadline_at"]))
                if earliest is None or dt < earliest:
                    earliest = dt
    return earliest


def _serialize_incidents_batch(
    db: Session,
    incidents: list[Incident],
    user: dict[str, Any],
) -> list[dict[str, Any]]:
    """Batch-load all related incident tables in 1 query per table (eliminates N+1 round-trips)."""
    if not incidents:
        return []

    inc_ids = [i.incident_id for i in incidents]
    role = user["role"]
    is_hospital = role == "hospital"
    need_comparison = role in {"dispatcher", "emt", "admin"}
    need_related = role in {"dispatcher", "admin"}
    now = sim_now()

    reports_by_inc: dict[str, list[Report]] = {}
    if not is_hospital:
        for r in (
            db.query(Report)
            .filter(Report.incident_id.in_(inc_ids))
            .order_by(Report.received_at.asc())
            .all()
        ):
            reports_by_inc.setdefault(r.incident_id, []).append(r)

    patients_by_inc: dict[str, list[Patient]] = {}
    all_patients: list[Patient] = (
        db.query(Patient)
        .filter(Patient.incident_id.in_(inc_ids))
        .order_by(Patient.created_at.asc())
        .all()
    )
    for p in all_patients:
        patients_by_inc.setdefault(p.incident_id, []).append(p)

    offers_by_inc: dict[str, list[UnitAssignment]] = {}
    for a in (
        db.query(UnitAssignment)
        .filter(UnitAssignment.incident_id.in_(inc_ids))
        .order_by(UnitAssignment.created_at.desc())
        .all()
    ):
        offers_by_inc.setdefault(a.incident_id, []).append(a)

    reqs_by_inc: dict[str, list[ReadinessRequest]] = {}
    latest_req_by_pat_fac: dict[tuple[str, str], ReadinessRequest] = {}
    for rq in (
        db.query(ReadinessRequest)
        .filter(ReadinessRequest.incident_id.in_(inc_ids))
        .order_by(ReadinessRequest.created_at.desc())
        .all()
    ):
        reqs_by_inc.setdefault(rq.incident_id, []).append(rq)
        latest_req_by_pat_fac.setdefault((rq.patient_id, rq.facility_id), rq)

    handovers_by_inc: dict[str, list[HandoverRecord]] = {}
    for h in (
        db.query(HandoverRecord)
        .filter(HandoverRecord.incident_id.in_(inc_ids))
        .order_by(HandoverRecord.created_at.desc())
        .all()
    ):
        handovers_by_inc.setdefault(h.incident_id, []).append(h)

    tasks_by_inc: dict[str, list[EscalationTask]] = {}
    for t in (
        db.query(EscalationTask)
        .filter(EscalationTask.incident_id.in_(inc_ids))
        .order_by(EscalationTask.due_at.asc())
        .all()
    ):
        tasks_by_inc.setdefault(t.incident_id, []).append(t)

    pat_ids = [p.patient_id for p in all_patients]
    obs_by_pat: dict[str, list[PatientObservation]] = {}
    if pat_ids:
        for o in (
            db.query(PatientObservation)
            .filter(PatientObservation.patient_id.in_(pat_ids))
            .order_by(PatientObservation.measured_at.desc())
            .all()
        ):
            bucket = obs_by_pat.setdefault(o.patient_id, [])
            if len(bucket) < 12:
                bucket.append(o)

    timeline_by_inc: dict[str, list[AuditEvent]] = {}
    if not is_hospital:
        for ev in (
            db.query(AuditEvent)
            .filter(AuditEvent.incident_id.in_(inc_ids))
            .order_by(AuditEvent.seq_id.asc())
            .all()
        ):
            bucket = timeline_by_inc.setdefault(ev.incident_id, [])
            if len(bucket) < 60:
                bucket.append(ev)

    sim_facilities: list[HospitalFacility] | None = None
    resources_by_fac: dict[str, list[HospitalResourceState]] | None = None
    if need_comparison:
        sim_facilities = (
            db.query(HospitalFacility)
            .filter(HospitalFacility.is_simulated.is_(True))
            .order_by(HospitalFacility.facility_id)
            .all()
        )
        resources_by_fac = {}
        for res in db.query(HospitalResourceState).all():
            resources_by_fac.setdefault(res.facility_id, []).append(res)

    open_incidents_pool: list[Incident] | None = None
    if need_related:
        open_incidents_pool = incidents if len(incidents) > 1 and all(i.status == "open" for i in incidents) else db.query(Incident).filter(Incident.status == "open").all()
        # Ensure we didn't miss an open incident outside the limited list when > 1 incident exists.
        if open_incidents_pool is incidents and len(incidents) >= 25:
            open_incidents_pool = db.query(Incident).filter(Incident.status == "open").all()

    results: list[dict[str, Any]] = []
    for inc in incidents:
        reports = reports_by_inc.get(inc.incident_id, [])
        patients = patients_by_inc.get(inc.incident_id, [])
        offers = offers_by_inc.get(inc.incident_id, [])
        requests_rows = reqs_by_inc.get(inc.incident_id, [])
        handovers = handovers_by_inc.get(inc.incident_id, [])
        tasks = tasks_by_inc.get(inc.incident_id, [])

        # Enforce strict role/org filtering on hospital view (P0.3)!
        if is_hospital:
            org = user["org_id"]
            requests_rows = [r for r in requests_rows if r.facility_id == org]
            handovers = [h for h in handovers if h.facility_id == org]
            patients = [
                p for p in patients
                if any(r.patient_id == p.patient_id for r in requests_rows)
                or p.confirmed_facility_id == org
            ]

        patient_list: list[dict[str, Any]] = []
        for p in patients:
            obs = obs_by_pat.get(p.patient_id, [])
            latest_obs = obs[0] if obs else None
            prev_obs = obs[1] if len(obs) > 1 else None
            delta = (
                (latest_obs.news2_score - prev_obs.news2_score)
                if (latest_obs and prev_obs and latest_obs.news2_score is not None and prev_obs.news2_score is not None)
                else 0
            )
            is_stale = (
                latest_obs is not None
                and (now - ensure_utc(latest_obs.measured_at)).total_seconds() > 120
            )
            patient_list.append(
                {
                    "patient_id": p.patient_id,
                    "alias": p.alias,
                    "verified_priority": p.verified_priority,
                    "required_capabilities": p.required_capabilities,
                    "desirable_capabilities": p.desirable_capabilities,
                    "needs_version": p.needs_version,
                    "medication_alert": p.medication_alert,
                    "confirmed_facility_id": p.confirmed_facility_id,
                    "destination_version": p.destination_version,
                    "status": p.status,
                    "latest_news2_score": p.latest_news2_score,
                    "latest_news2_label": p.latest_news2_label,
                    "news2_delta": delta,
                    "vitals_stale": is_stale,
                    "observations": [
                        {
                            "obs_id": o.obs_id,
                            "author_user_id": o.author_user_id,
                            "author_role": o.author_role,
                            "source": o.source,
                            "systolic_bp": o.systolic_bp,
                            "spo2": o.spo2,
                            "heart_rate": o.heart_rate,
                            "resp_rate": o.resp_rate,
                            "temp_c": o.temp_c,
                            "consciousness": o.consciousness,
                            "news2_score": o.news2_score,
                            "news2_label": o.news2_label,
                            "news2_flags": o.news2_flags,
                            "interventions": o.interventions,
                            "notes": o.notes,
                            "measured_at": ensure_utc(o.measured_at).isoformat(),
                        }
                        for o in obs
                    ],
                    "hospital_comparison": (
                        evaluate_hospital_comparison(
                            db,
                            p,
                            inc.latitude,
                            inc.longitude,
                            facilities=sim_facilities,
                            resources_by_fac=resources_by_fac,
                            latest_req_by_pat_fac=latest_req_by_pat_fac,
                        )
                        if need_comparison
                        else []
                    ),
                }
            )

        results.append(
            {
                "incident_id": inc.incident_id,
                "title": inc.title,
                "area": inc.area,
                "landmark": inc.landmark,
                "carriageway": inc.carriageway,
                "travel_direction": inc.travel_direction,
                "latitude": inc.latitude,
                "longitude": inc.longitude,
                "accuracy_m": inc.accuracy_m,
                "location_confidence": inc.location_confidence,
                "reported_type": inc.reported_type,
                "verified_priority": inc.verified_priority,
                "victim_count_reported": inc.victim_count_reported,
                "owner_user_id": inc.owner_user_id,
                "owner_name": inc.owner_name,
                "status": inc.status,
                "safety_verdict": inc.safety_verdict,
                "medication_alert": inc.medication_alert,
                "missing_fields": inc.missing_fields,
                "version": inc.version,
                "created_at": ensure_utc(inc.created_at).isoformat(),
                "updated_at": ensure_utc(inc.updated_at).isoformat(),
                "reports": (
                    [
                        {
                            "report_id": r.report_id,
                            "client_event_id": r.client_event_id,
                            "source": r.source,
                            "language": r.language,
                            "raw_transcript": r.raw_transcript,
                            "edited_transcript": r.edited_transcript,
                            "uncertain_fields": r.uncertain_fields,
                            "caller_lat": r.caller_lat,
                            "caller_lng": r.caller_lng,
                            "patient_at_caller_pin": r.patient_at_caller_pin,
                            "received_at": ensure_utc(r.received_at).isoformat(),
                        }
                        for r in reports
                    ]
                    if not is_hospital
                    else []
                ),
                "related_candidates": (
                    find_related_reports(db, inc, other_incidents=open_incidents_pool)
                    if need_related
                    else []
                ),
                "patients": patient_list,
                "assignments": [
                    {
                        "assignment_id": a.assignment_id,
                        "unit_id": a.unit_id,
                        "offer_status": a.offer_status,
                        "decline_reason": a.decline_reason,
                        "trip_stage": a.trip_stage,
                        "stoppage_reason": a.stoppage_reason,
                        "expires_at": ensure_utc(a.expires_at).isoformat(),
                        "version": a.version,
                        "crew_ready_at": ensure_utc(a.crew_ready_at).isoformat() if a.crew_ready_at else None,
                        "created_at": ensure_utc(a.created_at).isoformat(),
                        "responded_at": ensure_utc(a.responded_at).isoformat() if a.responded_at else None,
                    }
                    for a in offers
                ],
                "readiness_requests": [
                    {
                        "request_id": r.request_id,
                        "request_kind": r.request_kind,
                        "patient_id": r.patient_id,
                        "facility_id": r.facility_id,
                        "needs_version": r.needs_version,
                        "status": r.status,
                        "reason": r.reason,
                        "constraints": r.constraints,
                        "responder_user_id": r.responder_user_id,
                        "deadline_at": ensure_utc(r.deadline_at).isoformat(),
                        "responded_at": ensure_utc(r.responded_at).isoformat() if r.responded_at else None,
                        "preparation_state": r.preparation_state,
                        "prep_owner": r.prep_owner,
                        "version": r.version,
                        "is_reserved_bed": False,
                    }
                    for r in requests_rows
                ],
                "timeline": [
                    {
                        "seq_id": ev.seq_id,
                        "action": ev.action,
                        "actor_role": ev.actor_role,
                        "org_id": ev.org_id,
                        "previous_state": ev.previous_state,
                        "next_state": ev.next_state,
                        "meta": ev.meta_json,
                        "created_at": ensure_utc(ev.created_at).isoformat(),
                    }
                    for ev in timeline_by_inc.get(inc.incident_id, [])
                ],
                "handovers": [
                    {
                        "handover_id": h.handover_id,
                        "patient_id": h.patient_id,
                        "facility_id": h.facility_id,
                        "unit_id": h.unit_id,
                        "packet_version": h.packet_version,
                        "packet_json": h.packet_json,
                        "status": h.status,
                        "arrival_at": ensure_utc(h.arrival_at).isoformat() if h.arrival_at else None,
                        "receipt_at": ensure_utc(h.receipt_at).isoformat() if h.receipt_at else None,
                        "received_by": h.received_by,
                        "handover_ack_at": ensure_utc(h.handover_ack_at).isoformat() if h.handover_ack_at else None,
                        "receiving_clinician": h.receiving_clinician,
                        "verbal_fallback": h.verbal_fallback,
                    }
                    for h in handovers
                ],
                "tasks": [
                    {
                        "task_id": t.task_id,
                        "patient_id": t.patient_id,
                        "task_type": t.task_type,
                        "owner": t.owner,
                        "status": t.status,
                        "attempted_channel": t.attempted_channel,
                        "backup_action": t.backup_action,
                        "notes": t.notes,
                        "due_at": ensure_utc(t.due_at).isoformat(),
                        "acknowledged_at": ensure_utc(t.acknowledged_at).isoformat() if t.acknowledged_at else None,
                        "resolved_at": ensure_utc(t.resolved_at).isoformat() if t.resolved_at else None,
                    }
                    for t in tasks
                ],
            }
        )
    return results


def _serialize_incident_detail(db: Session, inc: Incident, user: dict[str, Any]) -> dict[str, Any]:
    return _serialize_incidents_batch(db, [inc], user)[0]


@router.get("/incidents", tags=["Incidents & Dispatch"])
def list_incidents(
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_staff),
) -> dict[str, Any]:
    cache_key = ("incidents", user.get("role"), user.get("org_id"), user.get("unit_id"))
    cached = get_cached_response(cache_key)
    if cached is not None:
        return cached
    sweep_expired_offers_and_requests(db)
    incidents = db.query(Incident).order_by(Incident.created_at.desc()).limit(25).all()

    if user["role"] == "hospital":
        org = user["org_id"]
        allowed_ids = {
            r[0]
            for r in db.query(ReadinessRequest.incident_id).filter(ReadinessRequest.facility_id == org).all()
        } | {
            p[0]
            for p in db.query(Patient.incident_id).filter(Patient.confirmed_facility_id == org).all()
        }
        incidents = [i for i in incidents if i.incident_id in allowed_ids]
    elif user["role"] in {"pilot", "emt"}:
        unit_id = user.get("unit_id")
        assigned_ids = {
            a[0]
            for a in db.query(UnitAssignment.incident_id)
            .filter(UnitAssignment.unit_id == unit_id, UnitAssignment.offer_status.in_(["offered", "accepted", "completed"]))
            .all()
        }
        incidents = [i for i in incidents if i.incident_id in assigned_ids]

    serialized = _serialize_incidents_batch(db, incidents, user)
    payload = {
        "sim_now": sim_now().isoformat(),
        "test_network": True,
        "incidents": serialized,
    }
    set_cached_response(cache_key, payload, earliest_deadline=_earliest_deadline_from_payload(serialized))
    return payload


@router.get("/incidents/{incident_id}", tags=["Incidents & Dispatch"])
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_staff),
) -> dict[str, Any]:
    sweep_expired_offers_and_requests(db)
    inc = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    if user["role"] == "hospital":
        has_access = (
            db.query(ReadinessRequest)
            .filter(ReadinessRequest.incident_id == incident_id, ReadinessRequest.facility_id == user["org_id"])
            .first()
            is not None
            or db.query(Patient)
            .filter(Patient.incident_id == incident_id, Patient.confirmed_facility_id == user["org_id"])
            .first()
            is not None
        )
        if not has_access:
            log_audit(db, action="unauthorized_read_blocked", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=incident_id)
            db.commit()
            raise HTTPException(status_code=403, detail="Hospital organization is not authorized for this incident.")
    elif user["role"] in {"pilot", "emt"}:
        has_access = (
            db.query(UnitAssignment)
            .filter(UnitAssignment.incident_id == incident_id, UnitAssignment.unit_id == user.get("unit_id"))
            .first()
            is not None
        )
        if not has_access:
            raise HTTPException(status_code=403, detail="Crew unit is not assigned to this incident.")
    return _serialize_incident_detail(db, inc, user)


@router.post("/incidents/{incident_id}/claim", tags=["Incidents & Dispatch"])
def claim_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    inc = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    inc.owner_user_id = user["sub"]
    inc.owner_name = user["display_name"]
    inc.version += 1
    inc.updated_at = sim_now()
    log_audit(db, action="incident_claimed", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=incident_id, version=inc.version)
    db.commit()
    return {"ok": True, "incident_id": incident_id, "owner_name": inc.owner_name}


@router.post("/incidents/{incident_id}/link", tags=["Incidents & Dispatch"])
def link_or_separate_reports(
    incident_id: str,
    payload: LinkReportsPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Link related reports into one incident (never deleting sources or averaging GPS), or undo."""
    if payload.action == "link":
        if not payload.target_incident_id:
            raise HTTPException(status_code=400, detail="target_incident_id required.")
        source_reports = db.query(Report).filter(Report.incident_id == payload.target_incident_id).all()
        if not source_reports:
            raise HTTPException(status_code=404, detail="No reports found in target incident.")
        for r in source_reports:
            r.incident_id = incident_id
            r.linked_by_user_id = user["sub"]
        target_inc = db.query(Incident).filter(Incident.incident_id == payload.target_incident_id).first()
        if target_inc:
            target_inc.status = "linked"
        log_audit(db, action="reports_linked", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=incident_id, meta={"from": payload.target_incident_id, "reason": payload.reason})
        db.commit()
        return {"ok": True, "action": "link", "linked_count": len(source_reports)}

    if payload.action == "undo":
        if not payload.report_id:
            raise HTTPException(status_code=400, detail="report_id required for undo.")
        rep = db.query(Report).filter(Report.report_id == payload.report_id).first()
        if rep is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        rep.incident_id = rep.original_incident_id
        orig_inc = db.query(Incident).filter(Incident.incident_id == rep.original_incident_id).first()
        if orig_inc:
            orig_inc.status = "open"
        log_audit(db, action="report_link_undone", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=rep.original_incident_id, meta={"report_id": rep.report_id})
        db.commit()
        return {"ok": True, "action": "undo", "restored_incident_id": rep.original_incident_id}

    log_audit(db, action="reports_kept_separate", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=incident_id, meta={"other": payload.target_incident_id})
    db.commit()
    return {"ok": True, "action": "separate"}


@router.post("/incidents/{incident_id}/patients", status_code=201, tags=["Incidents & Dispatch"])
def add_patient_slot(
    incident_id: str,
    payload: AddPatientPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "emt", "admin")),
) -> dict[str, Any]:
    inc = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    pid = f"PAT-{str(uuid.uuid4())[:6].upper()}"
    p = Patient(
        patient_id=pid,
        incident_id=incident_id,
        alias=payload.alias,
        verified_priority=payload.verified_priority,
        required_capabilities=payload.required_capabilities,
        desirable_capabilities=payload.desirable_capabilities,
        needs_version=1,
        status="open",
        created_at=sim_now(),
    )
    db.add(p)
    log_audit(db, action="patient_slot_added", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=incident_id, patient_id=pid)
    db.commit()
    return {"patient_id": pid, "alias": p.alias, "needs_version": 1}


# ─────────────────────────────────────────────────────────────────────────────
# Fleet & Atomic Assignments (P0.2 + D3 + C1–C2)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/units", tags=["Fleet & Assignments"])
def list_units(
    lat: float | None = Query(default=None),
    lng: float | None = Query(default=None),
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_staff),
) -> dict[str, Any]:
    cache_key = ("units", lat, lng)
    cached = get_cached_response(cache_key)
    if cached is not None:
        return cached
    sweep_expired_offers_and_requests(db)
    now = sim_now()
    units = db.query(FleetUnit).order_by(FleetUnit.unit_id).all()
    available_by_zone: dict[str, int] = {}
    for u in units:
        if u.status == "available":
            available_by_zone[u.zone] = available_by_zone.get(u.zone, 0) + 1

    out: list[dict[str, Any]] = []
    for u in units:
        gps_age = max(0, int((now - ensure_utc(u.gps_updated_at)).total_seconds()))
        dist_km = round(haversine_km(lat, lng, u.latitude, u.longitude), 2) if (lat is not None and lng is not None) else None
        out.append(
            {
                "unit_id": u.unit_id,
                "vehicle_number": u.vehicle_number,
                "unit_type": u.unit_type,
                "zone": u.zone,
                "capabilities": u.capabilities,
                "crew_names": u.crew_names,
                "latitude": u.latitude,
                "longitude": u.longitude,
                "gps_age_seconds": gps_age,
                "gps_stale": gps_age > 180,
                "status": u.status,
                "trip_stage": u.trip_stage,
                "stoppage_reason": u.stoppage_reason,
                "distance_km": dist_km,
                "eta_minutes": estimate_eta_minutes(dist_km) if dist_km is not None else None,
                "coverage_warning": (u.status == "available" and available_by_zone.get(u.zone, 0) == 1),
                "is_simulated": u.is_simulated,
            }
        )
    out_payload = {"units": out}
    set_cached_response(cache_key, out_payload)
    return out_payload


@router.post("/assignments", status_code=201, tags=["Fleet & Assignments"])
def create_atomic_assignment(
    payload: CreateAssignmentPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Reserve a vehicle atomically (fixes P0.2 — partial unique index + row lock)."""
    sweep_expired_offers_and_requests(db)
    inc = db.query(Incident).filter(Incident.incident_id == payload.incident_id).first()
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")

    # Row-level lock on Postgres; SQLite relies on partial UNIQUE index + IntegrityError.
    q = db.query(FleetUnit).filter(FleetUnit.unit_id == payload.unit_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        q = q.with_for_update()
    unit = q.first()
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit is not registered in the test fleet.")
    if unit.status != "available":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Unit {unit.unit_id} is currently '{unit.status}' and cannot be double-assigned.",
        )

    existing_active = (
        db.query(UnitAssignment)
        .filter(UnitAssignment.unit_id == payload.unit_id, UnitAssignment.offer_status.in_(["offered", "accepted"]))
        .first()
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflict: unit {unit.unit_id} already has active assignment {existing_active.assignment_id}.",
        )

    now = sim_now()
    aid = f"OFF-{str(uuid.uuid4())[:8].upper()}"
    offer = UnitAssignment(
        assignment_id=aid,
        incident_id=inc.incident_id,
        unit_id=unit.unit_id,
        offer_status="offered",
        assigned_by_user_id=user["sub"],
        expires_at=now + timedelta(seconds=payload.ttl_seconds),
        version=1,
        created_at=now,
    )
    unit.status = "reserved"
    db.add(offer)
    log_audit(
        db,
        action="unit_offered",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=inc.incident_id,
        previous_state="available",
        next_state="offered",
        version=1,
        meta={"unit_id": unit.unit_id, "assignment_id": aid, "ttl_seconds": payload.ttl_seconds},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Race condition blocked: unit {unit.unit_id} was assigned concurrently.",
        ) from exc

    return {
        "assignment_id": aid,
        "incident_id": inc.incident_id,
        "unit_id": unit.unit_id,
        "offer_status": "offered",
        "version": 1,
        "expires_at": offer.expires_at.isoformat(),
        "demo_note": "Unit reserved independently — hospital confirmation is NOT a prerequisite.",
    }


@router.post("/assignments/{assignment_id}/reply", tags=["Fleet & Assignments"])
def reply_to_assignment(
    assignment_id: str,
    payload: AssignmentReplyPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("pilot", "dispatcher", "admin")),
) -> dict[str, Any]:
    """Accept or decline a crew offer with strict version and expiry validation (T04/T05)."""
    sweep_expired_offers_and_requests(db)
    offer = db.query(UnitAssignment).filter(UnitAssignment.assignment_id == assignment_id).first()
    if offer is None:
        raise HTTPException(status_code=404, detail="Assignment offer not found.")
    if user["role"] == "pilot" and user.get("unit_id") != offer.unit_id:
        raise HTTPException(status_code=403, detail="Pilot is not authorized for this unit's offer.")

    if offer.offer_status != "offered" or payload.version != offer.version:
        log_audit(
            db,
            action="late_or_stale_offer_reply_rejected",
            actor_id=user["sub"],
            actor_role=user["role"],
            org_id=user["org_id"],
            incident_id=offer.incident_id,
            previous_state=offer.offer_status,
            next_state=offer.offer_status,
            version=payload.version,
            meta={"assignment_id": assignment_id, "attempted": payload.decision},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Offer is '{offer.offer_status}' (current v{offer.version}); late/stale reply rejected and audited.",
        )

    now = sim_now()
    unit = db.query(FleetUnit).filter(FleetUnit.unit_id == offer.unit_id).first()
    offer.responded_at = now
    offer.version += 1

    if payload.decision == "accept":
        offer.offer_status = "accepted"
        offer.trip_stage = "en_route"
        if unit:
            unit.status = "busy"
            unit.trip_stage = "en_route"
        next_state = "accepted"
    else:
        offer.offer_status = "declined"
        offer.decline_reason = payload.reason or "No reason supplied"
        if unit:
            unit.status = "available"
            unit.trip_stage = None
        next_state = "declined"
        db.add(
            EscalationTask(
                task_id=str(uuid.uuid4()),
                incident_id=offer.incident_id,
                task_type="crew_declined_offer",
                owner="dispatcher",
                status="open",
                attempted_channel="crew_app_offer",
                backup_action=f"Assign alternate unit ({offer.unit_id} declined: {offer.decline_reason})",
                due_at=now,
                created_at=now,
            )
        )

    log_audit(
        db,
        action=f"offer_{next_state}",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=offer.incident_id,
        previous_state="offered",
        next_state=next_state,
        version=offer.version,
        meta={"unit_id": offer.unit_id, "reason": payload.reason},
    )
    db.commit()
    return {"assignment_id": assignment_id, "offer_status": offer.offer_status, "version": offer.version}


@router.patch("/assignments/{assignment_id}/progress", tags=["Fleet & Assignments"])
def update_assignment_progress(
    assignment_id: str,
    payload: AssignmentProgressPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("pilot", "emt", "dispatcher", "admin")),
) -> dict[str, Any]:
    offer = db.query(UnitAssignment).filter(UnitAssignment.assignment_id == assignment_id).first()
    if offer is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if user["role"] in {"pilot", "emt"} and user.get("unit_id") != offer.unit_id:
        raise HTTPException(status_code=403, detail="Crew cannot update another vehicle.")
    if offer.offer_status != "accepted":
        raise HTTPException(status_code=409, detail="Only accepted assignments can update trip progress.")

    now = sim_now()
    unit = db.query(FleetUnit).filter(FleetUnit.unit_id == offer.unit_id).first()

    # Enforce T10: vehicle CANNOT become available ('crew_ready') until ALL open handovers are acknowledged!
    if payload.stage == "crew_ready":
        open_handovers = (
            db.query(HandoverRecord)
            .filter(
                HandoverRecord.incident_id == offer.incident_id,
                HandoverRecord.unit_id == offer.unit_id,
                HandoverRecord.status != "acknowledged",
            )
            .count()
        )
        if open_handovers > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot mark vehicle ready: clinical handover acknowledgement is still open.",
            )
        offer.offer_status = "completed"
        offer.trip_stage = "crew_ready"
        offer.crew_ready_at = now
        if unit:
            unit.status = "available"
            unit.trip_stage = None
            unit.stoppage_reason = None
    else:
        offer.trip_stage = payload.stage
        offer.stoppage_reason = payload.stoppage_reason
        if unit:
            unit.trip_stage = payload.stage
            unit.stoppage_reason = payload.stoppage_reason
            if payload.latitude is not None and payload.longitude is not None:
                unit.latitude = payload.latitude
                unit.longitude = payload.longitude
                unit.gps_updated_at = now

    log_audit(
        db,
        action="trip_progress_updated",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=offer.incident_id,
        next_state=payload.stage,
        meta={"stoppage_reason": payload.stoppage_reason},
    )
    db.commit()
    return {"assignment_id": assignment_id, "stage": payload.stage, "offer_status": offer.offer_status}


# ─────────────────────────────────────────────────────────────────────────────
# EMT Patient Assessment & Repeated Vitals / NEWS2 (C3 + P0.3!)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/patients/{patient_id}/observations", status_code=201, tags=["EMT Assessment & NEWS2"])
def record_patient_observation(
    patient_id: str,
    payload: ObservationPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("emt")),  # Strict separation: pilot CANNOT sign clinical assessment!
) -> dict[str, Any]:
    if user.get("role") != "emt":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.get('role')}' cannot sign clinical EMT observations.",
        )
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")

    if payload.client_obs_id:
        dup = db.query(PatientObservation).filter(PatientObservation.client_obs_id == payload.client_obs_id).first()
        if dup is not None:
            return {"idempotent_replay": True, "obs_id": dup.obs_id, "needs_version": patient.needs_version}

    now = sim_now()
    measured_at = now
    if payload.measured_at:
        try:
            measured_at = datetime.fromisoformat(payload.measured_at.replace("Z", "+00:00"))
        except ValueError:
            measured_at = now

    news2 = calculate_india_news2(
        resp_rate=payload.resp_rate,
        spo2=payload.spo2,
        temp_c=payload.temp_c,
        systolic_bp=payload.systolic_bp,
        heart_rate=payload.heart_rate,
        consciousness=payload.consciousness,
        context_flags=payload.context_flags,
    )

    obs_id = f"OBS-{str(uuid.uuid4())[:8].upper()}"
    obs = PatientObservation(
        obs_id=obs_id,
        patient_id=patient.patient_id,
        author_user_id=user["sub"],
        author_role=user["role"],
        source=payload.source,
        systolic_bp=payload.systolic_bp,
        spo2=payload.spo2,
        heart_rate=payload.heart_rate,
        resp_rate=payload.resp_rate,
        temp_c=payload.temp_c,
        consciousness=payload.consciousness,
        news2_score=news2["news2_score"],
        news2_label=news2["risk_label"],
        news2_flags=news2["clinical_flags"],
        interventions=payload.interventions,
        notes=payload.notes,
        measured_at=measured_at,
        received_at=now,
        client_obs_id=payload.client_obs_id,
    )
    db.add(obs)

    # Check medication mention in EMT notes too.
    if payload.notes:
        med = detect_medication_alert(payload.notes)
        if med:
            patient.medication_alert = med

    # Update patient latest vitals & one-way escalation.
    patient.latest_news2_score = news2["news2_score"]
    patient.latest_news2_label = news2["risk_label"]
    patient.latest_obs_at = measured_at
    if news2["risk_label"] == "CRITICAL":
        patient.verified_priority = "critical"
    elif news2["risk_label"] == "HIGH" and patient.verified_priority not in {"critical"}:
        patient.verified_priority = "high"

    # Needs-version bump if EMT adds new essential capability or NEWS2 suggests new critical need!
    existing_caps = set(patient.required_capabilities or [])
    new_caps = set(existing_caps)
    if payload.required_capabilities is not None:
        new_caps = set(payload.required_capabilities)
    new_caps.update(news2["suggested_capabilities"])

    needs_bumped = False
    superseded_count = 0
    if new_caps != existing_caps:
        patient.required_capabilities = sorted(new_caps)
        patient.needs_version += 1
        needs_bumped = True
        # Supersede earlier pending/accepted readiness replies so hospital MUST reconfirm!
        old_reqs = (
            db.query(ReadinessRequest)
            .filter(
                ReadinessRequest.patient_id == patient.patient_id,
                ReadinessRequest.status.in_(["pending", "accepted", "limited"]),
            )
            .all()
        )
        for r in old_reqs:
            r.status = "superseded"
            r.reason = f"Superseded by EMT needs v{patient.needs_version} ({', '.join(sorted(new_caps - existing_caps)) or 'requirements changed'})."
            superseded_count += 1
        if superseded_count > 0:
            db.add(
                EscalationTask(
                    task_id=str(uuid.uuid4()),
                    incident_id=patient.incident_id,
                    patient_id=patient.patient_id,
                    task_type="needs_changed_recheck",
                    owner="coordinator",
                    status="open",
                    attempted_channel="readiness_recheck",
                    backup_action=f"Re-confirm hospitals for needs v{patient.needs_version}: {', '.join(sorted(new_caps))}",
                    due_at=now + timedelta(seconds=30),
                    created_at=now,
                )
            )

    log_audit(
        db,
        action="observation_recorded",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=patient.incident_id,
        patient_id=patient.patient_id,
        version=patient.needs_version,
        meta={"news2_score": news2["news2_score"], "needs_bumped": needs_bumped, "superseded_requests": superseded_count},
    )
    db.commit()
    return {
        "obs_id": obs_id,
        "patient_id": patient.patient_id,
        "news2": news2,
        "needs_version": patient.needs_version,
        "needs_bumped": needs_bumped,
        "superseded_requests": superseded_count,
        "required_capabilities": patient.required_capabilities,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Hospitals, 4-Layer Freshness, Parallel Readiness & Destination (H1–H3, D5)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/hospitals/directory", tags=["Hospitals & Readiness"])
def get_hospital_directory(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return official Telangana directory entries (read-only) separately from SIM-A/B/C."""
    cache_key = ("hospitals_directory",)
    cached = get_cached_response(cache_key)
    if cached is not None:
        return cached
    now = sim_now()
    facs = db.query(HospitalFacility).order_by(HospitalFacility.facility_id).all()
    res_by_fac: dict[str, list[HospitalResourceState]] = {}
    for r in db.query(HospitalResourceState).all():
        res_by_fac.setdefault(r.facility_id, []).append(r)
    public_dir = []
    sim_nodes = []
    for f in facs:
        base = {
            "facility_id": f.facility_id,
            "name": f.name,
            "area": f.area,
            "latitude": f.latitude,
            "longitude": f.longitude,
            "is_directory_only": f.is_directory_only,
            "is_simulated": f.is_simulated,
            "outbound_enabled": f.outbound_enabled,
            "entrance_verified": f.entrance_verified,
            "published_bed_strength": f.published_bed_strength,
            "permanent_capabilities": f.permanent_capabilities,
            "directory_source": f.directory_source,
            "directory_status": f.directory_status,
            "scripted_role": f.scripted_role,
        }
        if f.is_directory_only:
            base["live_capacity"] = "Unknown (not onboarded)"
            public_dir.append(base)
        else:
            rows = res_by_fac.get(f.facility_id, [])
            base["resources"] = {
                r.resource_type: {
                    "value": "Unknown (expired)" if now > ensure_utc(r.expires_at) else r.status_value,
                    "expired": now > ensure_utc(r.expires_at),
                    "age_seconds": max(0, int((now - ensure_utc(r.updated_at)).total_seconds())),
                    "verified_by": r.verified_by,
                }
                for r in rows
            }
            sim_nodes.append(base)
    payload = {
        "official_directory_readonly": public_dir,
        "fictional_test_facilities": sim_nodes,
        "data_notice": "Official names are read-only directory entries. Fictional SIM-A/B/C never represent real hospitals.",
    }
    set_cached_response(cache_key, payload)
    return payload


@router.patch("/hospitals/{facility_id}/resources", tags=["Hospitals & Readiness"])
def update_facility_resource(
    facility_id: str,
    payload: ResourcePatchPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("hospital", "admin")),
) -> dict[str, Any]:
    if user["role"] == "hospital" and user.get("facility_id") != facility_id:
        raise HTTPException(status_code=403, detail="Cannot edit another hospital's availability.")
    fac = db.query(HospitalFacility).filter(HospitalFacility.facility_id == facility_id).first()
    if fac is None:
        raise HTTPException(status_code=404, detail="Facility not found.")
    if fac.is_directory_only:
        raise HTTPException(status_code=403, detail="Official directory entries are read-only until institutional onboarding.")
    now = sim_now()
    row = (
        db.query(HospitalResourceState)
        .filter(HospitalResourceState.facility_id == facility_id, HospitalResourceState.resource_type == payload.resource_type)
        .first()
    )
    if row is None:
        row = HospitalResourceState(
            resource_id=str(uuid.uuid4()),
            facility_id=facility_id,
            resource_type=payload.resource_type,
            status_value=payload.status_value,
            verified_by=user["sub"],
            updated_at=now,
            expires_at=now + timedelta(seconds=payload.freshness_seconds),
        )
        db.add(row)
    else:
        row.status_value = payload.status_value
        row.verified_by = user["sub"]
        row.updated_at = now
        row.expires_at = now + timedelta(seconds=payload.freshness_seconds)
    log_audit(db, action="resource_updated", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], meta={"facility_id": facility_id, "resource": payload.resource_type, "value": payload.status_value})
    db.commit()
    return {"ok": True, "facility_id": facility_id, "resource_type": payload.resource_type, "expires_at": row.expires_at.isoformat()}


@router.post("/readiness", status_code=201, tags=["Hospitals & Readiness"])
def send_parallel_readiness_requests(
    payload: CreateReadinessPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Send capped (<=3) parallel readiness requests to outbound-enabled test facilities only."""
    sweep_expired_offers_and_requests(db)
    patient = db.query(Patient).filter(Patient.patient_id == payload.patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")

    now = sim_now()
    created = []
    for fid in payload.facility_ids[:3]:
        fac = db.query(HospitalFacility).filter(HospitalFacility.facility_id == fid).first()
        if fac is None:
            raise HTTPException(status_code=404, detail=f"Facility {fid} not found.")
        if fac.is_directory_only or not fac.outbound_enabled:
            raise HTTPException(
                status_code=403,
                detail=f"Outbound requests to public directory facility {fid} ({fac.name}) are disabled until official onboarding.",
            )
        rid = f"REQ-{str(uuid.uuid4())[:8].upper()}"
        req = ReadinessRequest(
            request_id=rid,
            incident_id=patient.incident_id,
            patient_id=patient.patient_id,
            facility_id=fid,
            needs_version=patient.needs_version,
            status="pending",
            deadline_at=now + timedelta(seconds=payload.ttl_seconds),
            version=1,
            created_at=now,
        )
        db.add(req)
        db.add(
            NotificationLog(
                notif_id=str(uuid.uuid4()),
                incident_id=patient.incident_id,
                channel="hospital_request",
                recipient_ref=fid,
                delivery_state="sent",
                detail=f"Readiness request {rid} (needs v{patient.needs_version})",
                created_at=now,
            )
        )
        created.append({"request_id": rid, "facility_id": fid, "needs_version": patient.needs_version, "deadline_at": req.deadline_at.isoformat()})

    log_audit(db, action="readiness_requests_sent", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=patient.incident_id, patient_id=patient.patient_id, version=patient.needs_version, meta={"facilities": payload.facility_ids[:3]})
    db.commit()
    return {"created": created}


@router.post("/readiness/{request_id}/reply", tags=["Hospitals & Readiness"])
def reply_to_readiness_request(
    request_id: str,
    payload: ReadinessReplyPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("hospital")),
) -> dict[str, Any]:
    sweep_expired_offers_and_requests(db)
    req = db.query(ReadinessRequest).filter(ReadinessRequest.request_id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Readiness request not found.")
    if user.get("facility_id") != req.facility_id:
        raise HTTPException(status_code=403, detail="Hospital staff can only reply for their own facility.")

    patient = db.query(Patient).filter(Patient.patient_id == req.patient_id).first()
    if payload.needs_version is not None and payload.needs_version != patient.needs_version:
        raise HTTPException(status_code=409, detail="Reply bound to stale needs_version; refresh and reconfirm.")
    if req.status in {"expired", "released", "superseded"} and payload.decision != "withdrawn":
        log_audit(db, action="stale_hospital_reply_rejected", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=req.incident_id, patient_id=req.patient_id, meta={"request_id": request_id, "status": req.status, "request_kind": req.request_kind})
        db.commit()
        raise HTTPException(status_code=409, detail=f"Request is already '{req.status}'; late reply rejected and audited.")

    now = sim_now()
    prev = req.status
    req.status = payload.decision
    req.reason = payload.reason
    req.constraints = payload.constraints
    req.responder_user_id = user["sub"]
    req.responded_at = now
    req.version += 1

    backup_reconfirm_triggered = None
    # If facility withdraws an active confirmed destination → invalidate, NEVER auto-switch,
    # and ask any valid warm backup to RECONFIRM (Item 4)!
    if payload.decision == "withdrawn":
        req.preparation_state = "withdrawn"
        if patient and patient.confirmed_facility_id == req.facility_id:
            patient.confirmed_facility_id = None
            patient.destination_version += 1

            warm_backup = (
                db.query(ReadinessRequest)
                .filter(
                    ReadinessRequest.patient_id == req.patient_id,
                    ReadinessRequest.request_kind == "warm_backup",
                    ReadinessRequest.needs_version == patient.needs_version,
                    ReadinessRequest.status.in_(["accepted", "pending"]),
                    ReadinessRequest.facility_id != req.facility_id,
                )
                .order_by(ReadinessRequest.created_at.desc())
                .first()
            )
            if warm_backup is not None:
                warm_backup.status = "reconfirm_pending"
                warm_backup.deadline_at = now + timedelta(seconds=25)
                warm_backup.reason = f"Primary {req.facility_id} withdrew! Please RECONFIRM readiness (standby is NOT a reserved bed)."
                warm_backup.version += 1
                backup_reconfirm_triggered = warm_backup.facility_id
                db.add(
                    EscalationTask(
                        task_id=str(uuid.uuid4()),
                        incident_id=req.incident_id,
                        patient_id=req.patient_id,
                        task_type="warm_backup_reconfirm_requested",
                        owner="coordinator",
                        status="open",
                        attempted_channel="warm_backup_standby",
                        backup_action=f"Primary {req.facility_id} withdrew! Warm backup {warm_backup.facility_id} asked to RECONFIRM (25s countdown). Human must confirm destination.",
                        notes=payload.reason or "Mid-trip withdrawal",
                        due_at=now + timedelta(seconds=25),
                        created_at=now,
                    )
                )
                log_audit(
                    db,
                    action="warm_backup_reconfirm_requested",
                    actor_id=user["sub"],
                    actor_role=user["role"],
                    org_id=user["org_id"],
                    incident_id=req.incident_id,
                    patient_id=req.patient_id,
                    next_state="reconfirm_pending",
                    meta={"backup_facility_id": warm_backup.facility_id, "withdrawn_facility_id": req.facility_id},
                )
            else:
                db.add(
                    EscalationTask(
                        task_id=str(uuid.uuid4()),
                        incident_id=req.incident_id,
                        patient_id=req.patient_id,
                        task_type="destination_withdrawn_no_backup",
                        owner="coordinator",
                        status="open",
                        attempted_channel="hospital_portal",
                        backup_action=f"{req.facility_id} withdrew and NO warm backup exists! Search suitable hospitals again immediately.",
                        notes=payload.reason or "Mid-trip resource withdrawal",
                        due_at=now,
                        created_at=now,
                    )
                )
    elif payload.decision == "limited":
        db.add(
            EscalationTask(
                task_id=str(uuid.uuid4()),
                incident_id=req.incident_id,
                patient_id=req.patient_id,
                task_type="hospital_limited_reply",
                owner="coordinator",
                status="open",
                attempted_channel="hospital_portal",
                backup_action=f"{req.facility_id} limited ({', '.join(payload.constraints) or payload.reason}). Verify mismatch.",
                due_at=now + timedelta(seconds=30),
                created_at=now,
            )
        )

    log_audit(
        db,
        action=f"{req.request_kind}_{payload.decision}",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=req.incident_id,
        patient_id=req.patient_id,
        previous_state=prev,
        next_state=payload.decision,
        version=req.version,
        meta={"facility_id": req.facility_id, "reason": payload.reason, "request_kind": req.request_kind},
    )
    db.commit()
    return {
        "request_id": request_id,
        "request_kind": req.request_kind,
        "status": req.status,
        "needs_version": req.needs_version,
        "version": req.version,
        "backup_reconfirm_triggered": backup_reconfirm_triggered,
    }


@router.post("/readiness/{request_id}/preparation", tags=["Hospitals & Readiness"])
def update_preparation(
    request_id: str,
    payload: PreparationPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("hospital")),
) -> dict[str, Any]:
    req = db.query(ReadinessRequest).filter(ReadinessRequest.request_id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Readiness request not found.")
    if user.get("facility_id") != req.facility_id:
        raise HTTPException(status_code=403, detail="Unauthorized for this facility.")
    req.preparation_state = payload.preparation_state
    req.prep_owner = payload.prep_owner or user["display_name"]
    req.prep_updated_at = sim_now()
    log_audit(db, action=f"preparation_{payload.preparation_state}", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=req.incident_id, patient_id=req.patient_id, meta={"facility_id": req.facility_id, "reason": payload.reason})
    db.commit()
    return {"request_id": request_id, "preparation_state": req.preparation_state, "prep_owner": req.prep_owner}


@router.post("/patients/{patient_id}/destination", tags=["Hospitals & Readiness"])
def confirm_destination(
    patient_id: str,
    payload: DestinationConfirmPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Confirm one authorised destination per patient & release all other pending/accepted requests."""
    if payload.voice_only_origin:
        log_audit(db, action="voice_only_destination_blocked", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], patient_id=patient_id)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Voice message alone cannot authorize a destination change; independent authenticated confirmation required.",
        )

    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")

    accepted = (
        db.query(ReadinessRequest)
        .filter(
            ReadinessRequest.patient_id == patient_id,
            ReadinessRequest.facility_id == payload.facility_id,
            ReadinessRequest.status == "accepted",
            ReadinessRequest.needs_version == patient.needs_version,
        )
        .first()
    )
    if accepted is None:
        raise HTTPException(
            status_code=409,
            detail="Destination requires an active, current-version 'accepted' hospital response.",
        )

    # Confirm chosen destination & release non-backup alternatives cleanly.
    prev_dest = patient.confirmed_facility_id
    patient.confirmed_facility_id = payload.facility_id
    patient.destination_version += 1

    others = (
        db.query(ReadinessRequest)
        .filter(
            ReadinessRequest.patient_id == patient_id,
            ReadinessRequest.facility_id != payload.facility_id,
            ReadinessRequest.status.in_(["pending", "accepted", "limited"]),
        )
        .all()
    )
    released = []
    for o in others:
        o.status = "released"
        o.reason = "Another facility was confirmed; backup is NOT an implied bed hold."
        released.append(o.facility_id)

    log_audit(
        db,
        action="destination_confirmed",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=patient.incident_id,
        patient_id=patient_id,
        previous_state=prev_dest,
        next_state=payload.facility_id,
        version=patient.destination_version,
        meta={"released": released, "reason": payload.reason},
    )

    # Item 4: Warm Backup Hospital — for critical cases, send ONE standby request
    # to another suitable fictional facility (NOT a reserved bed; never auto-switches!).
    warm_backup_sent = None
    no_valid_backup = False
    if payload.send_warm_backup and patient.verified_priority in {"critical", "high"}:
        inc = db.query(Incident).filter(Incident.incident_id == patient.incident_id).first()
        candidates = evaluate_hospital_comparison(db, patient, inc.latitude if inc else None, inc.longitude if inc else None)
        # Skip the confirmed facility, confirmed mismatches, and facilities that already declined/withdrew this version.
        bad_ids = {
            r.facility_id
            for r in db.query(ReadinessRequest)
            .filter(
                ReadinessRequest.patient_id == patient_id,
                ReadinessRequest.needs_version == patient.needs_version,
                ReadinessRequest.status.in_(["declined", "withdrawn", "limited", "expired"]),
            )
            .all()
        }
        chosen_backup = next(
            (
                c for c in candidates
                if c["facility_id"] != payload.facility_id
                and c["facility_id"] not in bad_ids
                and c["fit_status"] != "excluded_mismatch"
                and not c["any_expired"]
            ),
            None,
        )
        if chosen_backup:
            now = sim_now()
            bid = f"BKP-{str(uuid.uuid4())[:8].upper()}"
            bkp_req = ReadinessRequest(
                request_id=bid,
                incident_id=patient.incident_id,
                patient_id=patient.patient_id,
                facility_id=chosen_backup["facility_id"],
                needs_version=patient.needs_version,
                request_kind="warm_backup",
                status="pending",
                reason="Standby request only — NOT a reserved bed.",
                deadline_at=now + timedelta(seconds=DEMO_HOSPITAL_REQUEST_TTL_SECONDS),
                version=1,
                created_at=now,
            )
            db.add(bkp_req)
            log_audit(
                db,
                action="warm_backup_requested",
                actor_id=user["sub"],
                actor_role=user["role"],
                org_id=user["org_id"],
                incident_id=patient.incident_id,
                patient_id=patient_id,
                next_state="pending",
                version=patient.needs_version,
                meta={"backup_facility_id": chosen_backup["facility_id"], "request_id": bid},
            )
            warm_backup_sent = {
                "request_id": bid,
                "facility_id": chosen_backup["facility_id"],
                "deadline_at": bkp_req.deadline_at.isoformat(),
                "is_reserved_bed": False,
            }
        else:
            no_valid_backup = True
            db.add(
                EscalationTask(
                    task_id=str(uuid.uuid4()),
                    incident_id=patient.incident_id,
                    patient_id=patient_id,
                    task_type="no_valid_warm_backup",
                    owner="coordinator",
                    status="open",
                    attempted_channel="warm_backup_search",
                    backup_action="No valid warm backup hospital found — search again manually.",
                    due_at=sim_now(),
                    created_at=sim_now(),
                )
            )

    db.commit()
    return {
        "patient_id": patient_id,
        "confirmed_facility_id": payload.facility_id,
        "destination_version": patient.destination_version,
        "released_facilities": released,
        "warm_backup_sent": warm_backup_sent,
        "no_valid_backup": no_valid_backup,
    }


@router.post("/patients/{patient_id}/warm-backup", status_code=201, tags=["Hospitals & Readiness"])
def send_manual_warm_backup(
    patient_id: str,
    payload: WarmBackupRequestPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Explicitly send or retry a warm backup standby request (NOT a reserved bed)."""
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if not patient.confirmed_facility_id:
        raise HTTPException(status_code=409, detail="Confirm a primary destination before sending a warm backup.")

    inc = db.query(Incident).filter(Incident.incident_id == patient.incident_id).first()
    candidates = evaluate_hospital_comparison(db, patient, inc.latitude if inc else None, inc.longitude if inc else None)
    if payload.facility_id:
        if payload.facility_id == patient.confirmed_facility_id:
            raise HTTPException(status_code=409, detail="Backup cannot be the same as the confirmed destination.")
        chosen = next((c for c in candidates if c["facility_id"] == payload.facility_id), None)
        if chosen is None or chosen["fit_status"] == "excluded_mismatch":
            raise HTTPException(status_code=409, detail="Selected backup hospital is unsuitable or not outbound-enabled.")
    else:
        chosen = next(
            (
                c for c in candidates
                if c["facility_id"] != patient.confirmed_facility_id
                and c["fit_status"] != "excluded_mismatch"
                and not c["any_expired"]
            ),
            None,
        )
    if chosen is None:
        raise HTTPException(status_code=404, detail="No valid warm backup hospital available — search again.")

    now = sim_now()
    bid = f"BKP-{str(uuid.uuid4())[:8].upper()}"
    bkp_req = ReadinessRequest(
        request_id=bid,
        incident_id=patient.incident_id,
        patient_id=patient.patient_id,
        facility_id=chosen["facility_id"],
        needs_version=patient.needs_version,
        request_kind="warm_backup",
        status="pending",
        reason="Standby request only — NOT a reserved bed.",
        deadline_at=now + timedelta(seconds=payload.ttl_seconds),
        version=1,
        created_at=now,
    )
    db.add(bkp_req)
    log_audit(db, action="warm_backup_requested", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=patient.incident_id, patient_id=patient_id, next_state="pending", meta={"backup_facility_id": chosen["facility_id"], "request_id": bid})
    db.commit()
    return {"request_id": bid, "facility_id": chosen["facility_id"], "deadline_at": bkp_req.deadline_at.isoformat(), "is_reserved_bed": False}


# ─────────────────────────────────────────────────────────────────────────────
# Handover Passport & Patient-Level Closure (H4 + A1 + T10)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/handover/{patient_id}/send", status_code=201, tags=["Handover & Closure"])
def send_handover_passport(
    patient_id: str,
    payload: HandoverSendPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("emt", "pilot", "dispatcher", "admin")),
) -> dict[str, Any]:
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if not patient.confirmed_facility_id:
        raise HTTPException(status_code=409, detail="Cannot send handover packet without a confirmed destination.")
    offer = (
        db.query(UnitAssignment)
        .filter(UnitAssignment.incident_id == patient.incident_id, UnitAssignment.offer_status == "accepted")
        .first()
    )
    obs = (
        db.query(PatientObservation)
        .filter(PatientObservation.patient_id == patient_id)
        .order_by(PatientObservation.measured_at.desc())
        .limit(6)
        .all()
    )
    now = sim_now()
    packet = {
        "patient_id": patient.patient_id,
        "alias": patient.alias,
        "priority": patient.verified_priority,
        "required_capabilities": patient.required_capabilities,
        "medication_alert": patient.medication_alert,
        "latest_news2_score": patient.latest_news2_score,
        "vitals_timeline": [
            {
                "bp": o.systolic_bp,
                "spo2": o.spo2,
                "hr": o.heart_rate,
                "rr": o.resp_rate,
                "avpu": o.consciousness,
                "news2": o.news2_score,
                "measured_at": ensure_utc(o.measured_at).isoformat(),
            }
            for o in obs
        ],
        "interventions": [o.interventions for o in obs if o.interventions],
        "source_role": user["role"],
        "sent_at": now.isoformat(),
    }
    hid = f"HOV-{str(uuid.uuid4())[:8].upper()}"
    rec = HandoverRecord(
        handover_id=hid,
        incident_id=patient.incident_id,
        patient_id=patient.patient_id,
        facility_id=patient.confirmed_facility_id,
        unit_id=offer.unit_id if offer else None,
        packet_version=patient.needs_version,
        packet_json=packet,
        arrival_at=now if payload.arrival_now else None,
        status="pending",
        created_at=now,
    )
    db.add(rec)
    log_audit(db, action="handover_sent", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=patient.incident_id, patient_id=patient.patient_id, meta={"handover_id": hid, "facility_id": patient.confirmed_facility_id})
    db.commit()
    return {"handover_id": hid, "status": "pending", "packet_version": rec.packet_version, "facility_id": rec.facility_id}


@router.post("/handover/{handover_id}/receive", tags=["Handover & Closure"])
def mark_handover_received(
    handover_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("hospital")),
) -> dict[str, Any]:
    rec = db.query(HandoverRecord).filter(HandoverRecord.handover_id == handover_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Handover not found.")
    if user.get("facility_id") != rec.facility_id:
        raise HTTPException(status_code=403, detail="Unauthorized for this hospital handover.")
    rec.receipt_at = sim_now()
    rec.received_by = user["display_name"]
    rec.status = "received"
    log_audit(db, action="handover_received", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=rec.incident_id, patient_id=rec.patient_id)
    db.commit()
    return {"handover_id": handover_id, "status": "received", "note": "Receipt recorded — clinical handover acknowledgement still required."}


@router.post("/handover/{handover_id}/ack", tags=["Handover & Closure"])
def acknowledge_handover(
    handover_id: str,
    payload: HandoverAckPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("hospital", "dispatcher", "admin")),
) -> dict[str, Any]:
    rec = db.query(HandoverRecord).filter(HandoverRecord.handover_id == handover_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Handover not found.")
    if user["role"] == "hospital" and user.get("facility_id") != rec.facility_id:
        raise HTTPException(status_code=403, detail="Unauthorized for this facility handover.")
    now = sim_now()
    rec.handover_ack_at = now
    rec.receiving_clinician = payload.receiving_clinician
    rec.verbal_fallback = payload.verbal_fallback
    rec.status = "acknowledged"
    if not rec.receipt_at:
        rec.receipt_at = now
        rec.received_by = payload.receiving_clinician
    log_audit(db, action="handover_acknowledged", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=rec.incident_id, patient_id=rec.patient_id, meta={"verbal_fallback": payload.verbal_fallback})
    db.commit()
    return {"handover_id": handover_id, "status": "acknowledged", "receiving_clinician": rec.receiving_clinician}


@router.post("/patients/{patient_id}/close", tags=["Handover & Closure"])
def close_patient(
    patient_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    acked = db.query(HandoverRecord).filter(HandoverRecord.patient_id == patient_id, HandoverRecord.status == "acknowledged").first()
    if acked is None:
        raise HTTPException(status_code=409, detail="Cannot close patient before clinical handover is acknowledged.")
    patient.status = "closed"
    patient.closed_at = sim_now()
    remaining_open = db.query(Patient).filter(Patient.incident_id == patient.incident_id, Patient.status != "closed").count()
    inc = db.query(Incident).filter(Incident.incident_id == patient.incident_id).first()
    if inc and remaining_open == 0:
        inc.status = "closed"
    log_audit(db, action="patient_closed", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=patient.incident_id, patient_id=patient_id, meta={"remaining_open_patients": remaining_open})
    db.commit()
    return {"patient_id": patient_id, "patient_status": "closed", "incident_status": inc.status if inc else "open", "remaining_open_patients": remaining_open}


# ─────────────────────────────────────────────────────────────────────────────
# Escalation Tasks, Family Links, Events, Analytics & Simulation Helpers
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/tasks", tags=["Escalation Tasks"])
def list_tasks(db: Session = Depends(get_db), user: dict[str, Any] = Depends(get_current_staff)) -> dict[str, Any]:
    cache_key = ("tasks",)
    cached = get_cached_response(cache_key)
    if cached is not None:
        return cached
    sweep_expired_offers_and_requests(db)
    rows = db.query(EscalationTask).order_by(EscalationTask.due_at.asc()).limit(100).all()
    out_tasks = {
        "tasks": [
            {
                "task_id": t.task_id,
                "incident_id": t.incident_id,
                "patient_id": t.patient_id,
                "task_type": t.task_type,
                "owner": t.owner,
                "status": t.status,
                "attempted_channel": t.attempted_channel,
                "backup_action": t.backup_action,
                "notes": t.notes,
                "due_at": ensure_utc(t.due_at).isoformat(),
                "acknowledged_at": ensure_utc(t.acknowledged_at).isoformat() if t.acknowledged_at else None,
                "resolved_at": ensure_utc(t.resolved_at).isoformat() if t.resolved_at else None,
            }
            for t in rows
        ]
    }
    set_cached_response(cache_key, out_tasks)
    return out_tasks


@router.post("/tasks/{task_id}/ack", tags=["Escalation Tasks"])
def ack_task(task_id: str, payload: TaskActionPayload, db: Session = Depends(get_db), user: dict[str, Any] = Depends(require_roles("dispatcher", "admin"))) -> dict[str, Any]:
    t = db.query(EscalationTask).filter(EscalationTask.task_id == task_id).first()
    if t is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    t.status = "acknowledged"
    t.acknowledged_at = sim_now()
    if payload.notes:
        t.notes = f"{t.notes or ''} | Ack: {payload.notes}".strip(" |")
    log_audit(db, action="task_acknowledged", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=t.incident_id, meta={"task_id": task_id})
    db.commit()
    return {"task_id": task_id, "status": t.status, "note": "Acknowledged separately — task remains unresolved."}


@router.post("/tasks/{task_id}/resolve", tags=["Escalation Tasks"])
def resolve_task(task_id: str, payload: TaskActionPayload, db: Session = Depends(get_db), user: dict[str, Any] = Depends(require_roles("dispatcher", "admin"))) -> dict[str, Any]:
    t = db.query(EscalationTask).filter(EscalationTask.task_id == task_id).first()
    if t is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    t.status = "resolved"
    t.resolved_at = sim_now()
    if payload.notes:
        t.notes = f"{t.notes or ''} | Resolved: {payload.notes}".strip(" |")
    log_audit(db, action="task_resolved", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=t.incident_id, meta={"task_id": task_id})
    db.commit()
    return {"task_id": task_id, "status": t.status}


@router.post("/family-links", status_code=201, tags=["Family Access"])
def create_family_link(
    payload: FamilyLinkPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    inc = db.query(Incident).filter(Incident.incident_id == payload.incident_id).first()
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    lid = f"FAM-{str(uuid.uuid4())[:8].upper()}"
    tok = issue_family_token(lid, inc.incident_id, ttl_seconds=payload.ttl_minutes * 60)
    link = FamilyShareLink(
        link_id=lid,
        incident_id=inc.incident_id,
        token_hash=hash_opaque_token(tok),
        recipient_label=payload.recipient_label,
        verified_contact=encrypt_pii(payload.verified_contact),
        delivery_status="queued",
        revoked=False,
        expires_at=sim_now() + timedelta(minutes=payload.ttl_minutes),
        created_at=sim_now(),
    )
    db.add(link)
    db.add(
        NotificationLog(
            notif_id=str(uuid.uuid4()),
            incident_id=inc.incident_id,
            channel="sms",
            recipient_ref=payload.recipient_label,
            delivery_state="queued",
            detail="Queued — delivery NOT yet confirmed.",
            created_at=sim_now(),
        )
    )
    db.commit()
    return {
        "link_id": lid,
        "family_token": tok,
        "delivery_status": "queued",
        "expires_at": link.expires_at.isoformat(),
        "notice": "Never claims family notified until delivery callback confirms 'delivered'.",
    }


@router.get("/family-links/{token}", tags=["Family Access"])
def view_family_logistics(token: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    claims = verify_token(token)
    if claims.get("scope") != "family_logistics":
        raise HTTPException(status_code=403, detail="Invalid family link scope.")
    link = db.query(FamilyShareLink).filter(FamilyShareLink.link_id == claims.get("link_id")).first()
    if link is None or link.revoked:
        raise HTTPException(status_code=403, detail="This family link has been revoked.")
    if sim_now() > ensure_utc(link.expires_at):
        raise HTTPException(status_code=403, detail="This family link has expired.")
    inc = db.query(Incident).filter(Incident.incident_id == link.incident_id).first()
    return {
        "incident_id": link.incident_id,
        "status": inc.status if inc else "unknown",
        "area": inc.area if inc else "unknown",
        "delivery_status": link.delivery_status,
        "privacy_notice": "Logistics only — no clinical notes, no payment requests, no identity walls.",
    }


@router.post("/family-links/{link_id}/revoke", tags=["Family Access"])
def revoke_family_link(
    link_id: str,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    link = db.query(FamilyShareLink).filter(FamilyShareLink.link_id == link_id).first()
    if link is None:
        raise HTTPException(status_code=404, detail="Family link not found.")
    link.revoked = True
    log_audit(db, action="family_link_revoked", actor_id=user["sub"], actor_role=user["role"], org_id=user["org_id"], incident_id=link.incident_id, meta={"link_id": link_id})
    db.commit()
    return {"link_id": link_id, "revoked": True}


@router.post("/family-links/{link_id}/delivery-status", tags=["Family Access"])
def update_family_delivery_status(
    link_id: str,
    payload: DeliveryStatusPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    link = db.query(FamilyShareLink).filter(FamilyShareLink.link_id == link_id).first()
    if link is None:
        raise HTTPException(status_code=404, detail="Family link not found.")
    link.delivery_status = payload.delivery_status
    db.add(
        NotificationLog(
            notif_id=str(uuid.uuid4()),
            incident_id=link.incident_id,
            channel="sms",
            recipient_ref=link.recipient_label,
            delivery_state=payload.delivery_status,
            detail=payload.detail or f"Callback status: {payload.delivery_status}",
            created_at=sim_now(),
        )
    )
    if payload.delivery_status in {"failed", "unknown"}:
        db.add(
            EscalationTask(
                task_id=str(uuid.uuid4()),
                incident_id=link.incident_id,
                task_type="family_delivery_unconfirmed",
                owner="coordinator",
                status="open",
                attempted_channel="sms",
                backup_action="Retry family notification; emergency care is NOT blocked.",
                due_at=sim_now(),
                created_at=sim_now(),
            )
        )
    db.commit()
    return {"link_id": link_id, "delivery_status": link.delivery_status}


@router.get("/events", tags=["Audit & Sync"])
def replay_events(
    after: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_staff),
) -> dict[str, Any]:
    """Role-scoped append-only event log for gap-fetch reconnect."""
    sweep_expired_offers_and_requests(db)
    rows = db.query(AuditEvent).filter(AuditEvent.seq_id > after).order_by(AuditEvent.seq_id.asc()).limit(200).all()
    if user["role"] == "hospital":
        rows = [r for r in rows if r.org_id == user["org_id"] or r.meta_json.get("facility_id") == user["org_id"]]
    return {
        "events": [
            {
                "seq_id": r.seq_id,
                "event_id": r.event_id,
                "incident_id": r.incident_id,
                "patient_id": r.patient_id,
                "actor_id": r.actor_id,
                "actor_role": r.actor_role,
                "org_id": r.org_id,
                "action": r.action,
                "previous_state": r.previous_state,
                "next_state": r.next_state,
                "version": r.version,
                "meta": r.meta_json,
                "created_at": ensure_utc(r.created_at).isoformat(),
            }
            for r in rows
        ],
        "last_seq": rows[-1].seq_id if rows else after,
    }


def _pct(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 2)


@router.post("/patients/{patient_id}/parse-vitals", tags=["EMT Assessment & NEWS2"])
def parse_emt_vitals_text(
    patient_id: str,
    payload: ParseVitalsTextPayload,
    user: dict[str, Any] = Depends(require_roles("emt", "dispatcher", "admin")),
) -> dict[str, Any]:
    """Parse spoken or typed EMT vitals into editable numeric fields + preview NEWS2."""
    parsed = parse_vitals_from_text(payload.text)
    preview = calculate_india_news2(
        resp_rate=parsed["resp_rate"],
        spo2=parsed["spo2"],
        temp_c=parsed["temp_c"],
        systolic_bp=parsed["systolic_bp"],
        heart_rate=parsed["heart_rate"],
        consciousness=parsed["consciousness"],
    )
    return {"patient_id": patient_id, "parsed": parsed, "news2_preview": preview}


@router.post("/readiness/{request_id}/simulate-call", tags=["Hospitals & Readiness"])
def simulate_hospital_telephony_call(
    request_id: str,
    payload: SimulateCallPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    """Log a SIMULATED telephony call outcome — never dials a real phone number or grants acceptance."""
    req = db.query(ReadinessRequest).filter(ReadinessRequest.request_id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Readiness request not found.")
    now = sim_now()
    for state in ("ringing", payload.outcome):
        db.add(
            NotificationLog(
                notif_id=str(uuid.uuid4()),
                incident_id=req.incident_id,
                channel="call_simulated",
                recipient_ref=req.facility_id,
                delivery_state=state,
                detail=f"SIMULATED call for {request_id} (outcome={state}); does NOT accept hospital bed.",
                created_at=now,
            )
        )
    log_audit(
        db,
        action="hospital_call_simulated",
        actor_id=user["sub"],
        actor_role=user["role"],
        org_id=user["org_id"],
        incident_id=req.incident_id,
        patient_id=req.patient_id,
        meta={"facility_id": req.facility_id, "outcome": payload.outcome, "simulated": True},
    )
    db.commit()
    return {
        "request_id": request_id,
        "facility_id": req.facility_id,
        "simulated_outcome": payload.outcome,
        "acceptance_changed": False,
        "notice": "SIMULATED ONLY — a phone call never replaces authenticated hospital acceptance.",
    }


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket, token: str = Query(...)) -> None:
    """Authenticated WebSocket live-event push scoped by role & organization."""
    try:
        user = verify_token(token)
        if user.get("scope") != "staff":
            await websocket.close(code=1008)
            return
    except HTTPException:
        await websocket.close(code=1008)
        return

    conn = await broadcaster.connect(websocket, user)
    try:
        await websocket.send_json({"type": "connected", "role": user.get("role"), "org_id": user.get("org_id")})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        broadcaster.disconnect(conn)
    except Exception:
        broadcaster.disconnect(conn)


@router.get("/admin/analytics", tags=["Admin & Analytics"])
def delay_analytics(
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("admin", "dispatcher")),
) -> dict[str, Any]:
    """PII-free stage delay breakdown (median & P90) and unresolved counts."""
    sweep_expired_offers_and_requests(db)
    incidents = db.query(Incident).all()
    offers = db.query(UnitAssignment).all()
    reqs = db.query(ReadinessRequest).all()
    handovers = db.query(HandoverRecord).all()

    assign_accept_s = [
        (ensure_utc(a.responded_at) - ensure_utc(a.created_at)).total_seconds()
        for a in offers if a.responded_at and a.offer_status in {"accepted", "completed"}
    ]
    hosp_reply_s = [
        (ensure_utc(r.responded_at) - ensure_utc(r.created_at)).total_seconds()
        for r in reqs if r.responded_at and r.status in {"accepted", "limited", "declined"}
    ]
    arrival_to_ack_s = [
        (ensure_utc(h.handover_ack_at) - ensure_utc(h.arrival_at)).total_seconds()
        for h in handovers if h.handover_ack_at and h.arrival_at
    ]

    return {
        "notice": "Aggregate PII-free operational metrics from TEST NETWORK events only.",
        "capabilities": {
            "geo_backend": get_geo_backend_name(),
            "routing": "osrm_live_with_haversine_fallback",
            "realtime": "websocket_with_polling_fallback",
            "pii_encryption": "fernet_aes128_hmac",
            "ws_active_connections": broadcaster.active_connections,
        },
        "counts": {
            "incidents_total": len(incidents),
            "incidents_open": sum(1 for i in incidents if i.status == "open"),
            "offers_total": len(offers),
            "offers_expired": sum(1 for a in offers if a.offer_status == "expired"),
            "requests_total": len(reqs),
            "requests_unresolved": sum(1 for r in reqs if r.status in {"pending", "expired", "withdrawn"}),
            "handovers_open": sum(1 for h in handovers if h.status != "acknowledged"),
        },
        "intervals_seconds": {
            "crew_accept": {"median": _pct(assign_accept_s, 50), "p90": _pct(assign_accept_s, 90), "n": len(assign_accept_s)},
            "hospital_reply": {"median": _pct(hosp_reply_s, 50), "p90": _pct(hosp_reply_s, 90), "n": len(hosp_reply_s)},
            "arrival_to_handover": {"median": _pct(arrival_to_ack_s, 50), "p90": _pct(arrival_to_ack_s, 90), "n": len(arrival_to_ack_s)},
        },
    }


@router.get("/admin/audit-export", tags=["Admin & Analytics"])
def export_audit_log(
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    rows = db.query(AuditEvent).order_by(AuditEvent.seq_id.asc()).all()
    return {
        "exported_at": sim_now().isoformat(),
        "test_network": True,
        "count": len(rows),
        "events": [
            {
                "seq_id": r.seq_id,
                "incident_id": r.incident_id,
                "actor_role": r.actor_role,
                "org_id": r.org_id,
                "action": r.action,
                "previous_state": r.previous_state,
                "next_state": r.next_state,
                "version": r.version,
                "meta": r.meta_json,
                "created_at": ensure_utc(r.created_at).isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/simulation/advance-clock", tags=["Simulation Controls"])
def sim_advance_clock(
    payload: AdvanceClockPayload,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("dispatcher", "admin")),
) -> dict[str, Any]:
    new_time = advance_sim_clock(payload.seconds)
    invalidate_read_cache()
    swept = sweep_expired_offers_and_requests(db, force=True)
    return {"sim_now": new_time.isoformat(), "advanced_seconds": payload.seconds, **swept}


@router.post("/simulation/reset", tags=["Simulation Controls"])
def sim_reset(
    payload: ResetDemoPayload | None = None,
    db: Session = Depends(get_db),
    user: dict[str, Any] = Depends(require_roles("admin", "dispatcher")),
) -> dict[str, Any]:
    """One-click demo reset with clean sample data (strictly fictional hospitals)."""
    seed_sample = True if payload is None else payload.seed_sample
    reset_sim_clock()
    invalidate_read_cache()

    for model_cls in (
        NotificationLog,
        FamilyShareLink,
        EscalationTask,
        HandoverRecord,
        ReadinessRequest,
        PatientObservation,
        UnitAssignment,
        Patient,
        Report,
        Incident,
        AuditEvent,
    ):
        db.query(model_cls).delete()
    db.commit()

    seed_hyderabad_pilot_data(db, force_reset_sim_resources=True)

    sample_inc = None
    if seed_sample:
        sample_res = _create_report_internal(
            db,
            CreateReportPayload(
                client_event_id="DEMO-SAMPLE-01",
                source="app_sos",
                language="te",
                raw_transcript="Punjagutta flyover bike accident, iddaru injured, unconscious and heavy bleeding, takes warfarin",
                latitude=17.4235,
                longitude=78.4508,
                accuracy_m=15,
                landmark="Punjagutta flyover",
                carriageway="Eastbound",
                travel_direction="Toward Secunderabad",
                victim_count_reported=2,
                area="Punjagutta, Hyderabad (Test Zone)",
            ),
            actor=user,
        )
        sample_inc = sample_res["incident_id"]

    return {
        "ok": True,
        "sim_now": sim_now().isoformat(),
        "sample_incident_id": sample_inc,
        "note": "Demo reset complete with fictional SIM-A/B/C test facilities only.",
    }
