from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.sql import func

from database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Legacy v1 tables (retained for backward compatibility)
# ─────────────────────────────────────────────────────────────────────────────

class Emergency(Base):
    """Legacy SQLAlchemy model for the emergencies table."""

    __tablename__ = "emergencies"

    emergency_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    emergency_type = Column(String(100), nullable=False, index=True)
    patient_condition = Column(Text, nullable=False)
    injury_details = Column(Text, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    severity = Column(String(50), nullable=False, index=True)
    status = Column(String(50), nullable=False, default="reported", index=True)
    assigned_hospital_id = Column(String(64), nullable=True)
    assigned_hospital_name = Column(String(200), nullable=True)
    assigned_ambulance_id = Column(String(64), nullable=True)
    assigned_eta_minutes = Column(Integer, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Ambulance(Base):
    """Legacy registered ambulance drivers/units."""

    __tablename__ = "ambulances"

    ambulance_id = Column(String(64), primary_key=True, index=True)
    ambulance_name = Column(String(120), nullable=False)
    vehicle_number = Column(String(64), nullable=False)
    unit_type = Column(String(80), nullable=False, default="ALS (Registered Unit)")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String(50), nullable=False, default="available", index=True)
    is_simulated = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Hospital(Base):
    """Legacy live registered hospitals."""

    __tablename__ = "hospitals"

    hospital_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    area = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    er_available = Column(Boolean, nullable=False, default=True)
    icu_beds_available = Column(Integer, nullable=False, default=5)
    general_beds_available = Column(Integer, nullable=False, default=20)
    specialties = Column(JSON, nullable=False, default=list)
    equipment = Column(JSON, nullable=False, default=list)
    doctors_on_duty = Column(Integer, nullable=False, default=6)
    specialists_on_duty = Column(JSON, nullable=False, default=list)
    phone = Column(String(64), nullable=False, default="+91-44-0000-0108")
    is_simulated = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# v2 Shared-Case, Expiring-Readiness & Handoff-Recovery Schema (PS 22 Spec)
# ─────────────────────────────────────────────────────────────────────────────

class Incident(Base):
    __tablename__ = "gh_incidents"

    incident_id = Column(String(36), primary_key=True, index=True)
    title = Column(String(200), nullable=False, default="Unverified emergency report")
    area = Column(String(160), nullable=True)
    landmark = Column(String(200), nullable=True)
    carriageway = Column(String(80), nullable=True)
    travel_direction = Column(String(80), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    accuracy_m = Column(Float, nullable=True)
    location_confidence = Column(String(40), nullable=False, default="unknown")
    reported_type = Column(String(100), nullable=False, default="unclassified")
    verified_priority = Column(String(32), nullable=False, default="unverified")
    victim_count_reported = Column(Integer, nullable=True)
    owner_user_id = Column(String(64), nullable=True)
    owner_name = Column(String(120), nullable=True)
    status = Column(String(40), nullable=False, default="open", index=True)
    safety_verdict = Column(String(20), nullable=False, default="ESCALATE")
    medication_alert = Column(JSON, nullable=True)
    missing_fields = Column(JSON, nullable=False, default=list)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)


class Report(Base):
    __tablename__ = "gh_reports"
    __table_args__ = (UniqueConstraint("client_event_id", name="uq_gh_reports_client_event_id"),)

    report_id = Column(String(36), primary_key=True, index=True)
    client_event_id = Column(String(120), nullable=False, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    original_incident_id = Column(String(36), nullable=False)
    source = Column(String(40), nullable=False, default="app_sos")  # app_sos | phone_manual | auto_crash_unverified
    language = Column(String(12), nullable=False, default="en")
    raw_transcript = Column(Text, nullable=False, default="")
    edited_transcript = Column(Text, nullable=True)
    extracted_json = Column(JSON, nullable=False, default=dict)
    uncertain_fields = Column(JSON, nullable=False, default=list)
    caller_lat = Column(Float, nullable=True)
    caller_lng = Column(Float, nullable=True)
    patient_lat = Column(Float, nullable=True)
    patient_lng = Column(Float, nullable=True)
    patient_at_caller_pin = Column(Boolean, nullable=True)
    accuracy_m = Column(Float, nullable=True)
    callback_number = Column(String(40), nullable=True)
    linked_by_user_id = Column(String(64), nullable=True)
    status_token_hash = Column(String(64), nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=False)
    source_time = Column(DateTime(timezone=True), nullable=True)


class Patient(Base):
    __tablename__ = "gh_patients"

    patient_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    alias = Column(String(80), nullable=False)
    verified_priority = Column(String(32), nullable=False, default="unverified")
    required_capabilities = Column(JSON, nullable=False, default=list)
    desirable_capabilities = Column(JSON, nullable=False, default=list)
    needs_version = Column(Integer, nullable=False, default=1)
    medication_alert = Column(JSON, nullable=True)
    confirmed_facility_id = Column(String(64), nullable=True)
    destination_version = Column(Integer, nullable=False, default=0)
    status = Column(String(40), nullable=False, default="open", index=True)  # open | closed
    latest_news2_score = Column(Integer, nullable=True)
    latest_news2_label = Column(String(32), nullable=True)
    latest_obs_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)


class PatientObservation(Base):
    __tablename__ = "gh_patient_observations"

    obs_id = Column(String(36), primary_key=True, index=True)
    patient_id = Column(String(36), nullable=False, index=True)
    author_user_id = Column(String(64), nullable=False)
    author_role = Column(String(32), nullable=False)
    source = Column(String(32), nullable=False, default="emt_verified")  # reported | emt_verified
    systolic_bp = Column(Integer, nullable=True)
    spo2 = Column(Integer, nullable=True)
    heart_rate = Column(Integer, nullable=True)
    resp_rate = Column(Integer, nullable=True)
    temp_c = Column(Float, nullable=True)
    consciousness = Column(String(24), nullable=False, default="Unknown")
    news2_score = Column(Integer, nullable=True)
    news2_label = Column(String(32), nullable=True)
    news2_flags = Column(JSON, nullable=False, default=list)
    interventions = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    measured_at = Column(DateTime(timezone=True), nullable=False)
    received_at = Column(DateTime(timezone=True), nullable=False)
    client_obs_id = Column(String(120), nullable=True, unique=True)


class FleetUnit(Base):
    __tablename__ = "gh_fleet_units"

    unit_id = Column(String(64), primary_key=True, index=True)
    vehicle_number = Column(String(64), nullable=False)
    unit_type = Column(String(80), nullable=False)
    zone = Column(String(80), nullable=False)
    capabilities = Column(JSON, nullable=False, default=list)
    crew_names = Column(String(160), nullable=False, default="")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    gps_updated_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(40), nullable=False, default="available")  # available | reserved | busy | offline
    trip_stage = Column(String(40), nullable=True)  # en_route | at_scene | patient_onboard | transporting | at_hospital | crew_ready
    stoppage_reason = Column(String(160), nullable=True)
    is_simulated = Column(Boolean, nullable=False, default=True)
    verified = Column(Boolean, nullable=False, default=True)


class UnitAssignment(Base):
    __tablename__ = "gh_unit_assignments"
    __table_args__ = (
        # Guarantees at DB level that a unit can have at most ONE active offer/accepted assignment.
        Index(
            "uq_gh_active_unit_assignment",
            "unit_id",
            unique=True,
            sqlite_where=text("offer_status IN ('offered', 'accepted')"),
            postgresql_where=text("offer_status IN ('offered', 'accepted')"),
        ),
    )

    assignment_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    unit_id = Column(String(64), nullable=False, index=True)
    offer_status = Column(String(32), nullable=False, default="offered", index=True)  # offered | accepted | declined | expired | superseded | completed
    decline_reason = Column(String(200), nullable=True)
    trip_stage = Column(String(40), nullable=True)
    stoppage_reason = Column(String(200), nullable=True)
    assigned_by_user_id = Column(String(64), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    crew_ready_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    responded_at = Column(DateTime(timezone=True), nullable=True)


class HospitalFacility(Base):
    __tablename__ = "gh_hospital_facilities"

    facility_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    area = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    is_directory_only = Column(Boolean, nullable=False, default=False)
    is_simulated = Column(Boolean, nullable=False, default=False)
    outbound_enabled = Column(Boolean, nullable=False, default=False)
    entrance_verified = Column(Boolean, nullable=False, default=False)
    published_bed_strength = Column(Integer, nullable=True)
    permanent_capabilities = Column(JSON, nullable=False, default=list)
    directory_source = Column(String(200), nullable=False, default="")
    directory_status = Column(String(200), nullable=False, default="")
    scripted_role = Column(String(220), nullable=True)


class HospitalResourceState(Base):
    __tablename__ = "gh_hospital_resources"
    __table_args__ = (UniqueConstraint("facility_id", "resource_type", name="uq_facility_resource"),)

    resource_id = Column(String(36), primary_key=True, index=True)
    facility_id = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(80), nullable=False)
    status_value = Column(String(120), nullable=False)
    verified_by = Column(String(80), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class ReadinessRequest(Base):
    __tablename__ = "gh_readiness_requests"

    request_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    patient_id = Column(String(36), nullable=False, index=True)
    facility_id = Column(String(64), nullable=False, index=True)
    needs_version = Column(Integer, nullable=False, default=1)
    request_kind = Column(String(24), nullable=False, default="primary")  # primary | warm_backup
    status = Column(String(32), nullable=False, default="pending", index=True)
    # pending | accepted | limited | declined | need_info | expired | withdrawn | superseded | released | reconfirm_pending
    reason = Column(String(240), nullable=True)
    constraints = Column(JSON, nullable=False, default=list)
    responder_user_id = Column(String(64), nullable=True)
    deadline_at = Column(DateTime(timezone=True), nullable=False)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    preparation_state = Column(String(32), nullable=False, default="not_started")  # not_started | preparing | ready | withdrawn
    prep_owner = Column(String(80), nullable=True)
    prep_updated_at = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False)


class HandoverRecord(Base):
    __tablename__ = "gh_handovers"

    handover_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    patient_id = Column(String(36), nullable=False, index=True)
    facility_id = Column(String(64), nullable=False, index=True)
    unit_id = Column(String(64), nullable=True)
    packet_version = Column(Integer, nullable=False, default=1)
    packet_json = Column(JSON, nullable=False, default=dict)
    arrival_at = Column(DateTime(timezone=True), nullable=True)
    receipt_at = Column(DateTime(timezone=True), nullable=True)
    received_by = Column(String(80), nullable=True)
    handover_ack_at = Column(DateTime(timezone=True), nullable=True)
    receiving_clinician = Column(String(80), nullable=True)
    verbal_fallback = Column(Boolean, nullable=False, default=False)
    status = Column(String(32), nullable=False, default="pending")  # pending | received | acknowledged
    created_at = Column(DateTime(timezone=True), nullable=False)


class EscalationTask(Base):
    __tablename__ = "gh_escalation_tasks"

    task_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    patient_id = Column(String(36), nullable=True)
    task_type = Column(String(64), nullable=False)
    owner = Column(String(80), nullable=False, default="dispatcher")
    status = Column(String(32), nullable=False, default="open", index=True)  # open | acknowledged | resolved
    attempted_channel = Column(String(64), nullable=True)
    backup_action = Column(String(160), nullable=True)
    notes = Column(Text, nullable=True)
    due_at = Column(DateTime(timezone=True), nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)


class FamilyShareLink(Base):
    __tablename__ = "gh_family_links"

    link_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    recipient_label = Column(String(100), nullable=False)
    verified_contact = Column(String(64), nullable=False)
    delivery_status = Column(String(32), nullable=False, default="queued")  # queued | sent | delivered | failed | unknown
    revoked = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)


class NotificationLog(Base):
    __tablename__ = "gh_notifications"

    notif_id = Column(String(36), primary_key=True, index=True)
    incident_id = Column(String(36), nullable=False, index=True)
    channel = Column(String(40), nullable=False)  # sms | call | push | hospital_request
    recipient_ref = Column(String(100), nullable=False)
    delivery_state = Column(String(32), nullable=False)  # queued | ringing | sent | delivered | failed | unknown | busy | no_answer
    detail = Column(String(240), nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False)


class AuditEvent(Base):
    __tablename__ = "gh_audit_events"

    seq_id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(36), nullable=False, unique=True, index=True)
    incident_id = Column(String(36), nullable=True, index=True)
    patient_id = Column(String(36), nullable=True)
    actor_id = Column(String(64), nullable=False)
    actor_role = Column(String(32), nullable=False)
    org_id = Column(String(64), nullable=False)
    action = Column(String(80), nullable=False, index=True)
    previous_state = Column(String(80), nullable=True)
    next_state = Column(String(80), nullable=True)
    version = Column(Integer, nullable=True)
    meta_json = Column(JSON, nullable=False, default=dict)  # Never stores raw clinical text/PII
    created_at = Column(DateTime(timezone=True), nullable=False)
