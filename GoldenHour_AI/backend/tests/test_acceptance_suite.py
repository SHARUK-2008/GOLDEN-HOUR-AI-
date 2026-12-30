"""Automated Acceptance Test Suite covering P0.1–P0.4 and T01–T12 (PS 22 Spec).

Uses an isolated in-memory/temp SQLite database and calls FastAPI route handlers
directly (plus concurrent threading for the double-assignment race test), so it
runs in seconds with zero external dependencies and never touches production DB.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

_TMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.name}"

from fastapi import HTTPException  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import models  # noqa: E402
from database import Base, SessionLocal, engine  # noqa: E402
from routes import v2_coordination as v2  # noqa: E402
from routes.bystander import trigger_auto_sos  # noqa: E402
from schemas import AutoSosRequest, FamilyContact  # noqa: E402
from services.auth_service import authenticate_demo_user, verify_token  # noqa: E402
from services.coordination_service import (  # noqa: E402
    advance_sim_clock,
    reset_sim_clock,
    seed_hyderabad_pilot_data,
)
from services.first_aid_service import get_first_aid_guidance  # noqa: E402
from services.news2_service import calculate_india_news2, parse_vitals_from_text  # noqa: E402
from services.safety_gate import evaluate_safety_gate  # noqa: E402


class GoldenHourAcceptanceSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    def setUp(self) -> None:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        reset_sim_clock()
        self.db: Session = SessionLocal()
        seed_hyderabad_pilot_data(self.db, force_reset_sim_resources=True)
        self.dispatcher = authenticate_demo_user("dispatcher1", "1122")["user"]
        self.pilot1 = authenticate_demo_user("pilot1", "2201")["user"]
        self.emt1 = authenticate_demo_user("emt1", "2202")["user"]
        self.hosp_a = authenticate_demo_user("hosp_a", "3301")["user"]
        self.hosp_b = authenticate_demo_user("hosp_b", "3302")["user"]
        self.hosp_c = authenticate_demo_user("hosp_c", "3303")["user"]
        self.admin = authenticate_demo_user("admin1", "9900")["user"]

    def tearDown(self) -> None:
        self.db.close()

    # ── P0.1 / T02: Red-flag precedence, negation, dosing REFUSE ─────────────
    def test_p0_1_and_t02_red_flag_overrides_bleeding_and_negation(self) -> None:
        card = get_first_aid_guidance(
            "road_accident",
            "bike accident, heavy bleeding, unconscious and not breathing",
            language="te",
        )
        self.assertEqual(card["category"], "cardiac_arrest")
        self.assertTrue(card["suppressed_lower_priority"])
        self.assertEqual(card["review_status"], "requires_clinician_review")

        negated = get_first_aid_guidance(
            "emergency",
            "road accident, no bleeding, patient is fine",
            language="en",
        )
        self.assertNotEqual(negated["category"], "bleeding")
        self.assertIn("bleeding", negated["negations_detected"])

        tamil_rf = get_first_aid_guidance("accident", "மயக்கம் சுவாசம் இல்லை இரத்தம்", language="ta")
        self.assertEqual(tamil_rf["category"], "cardiac_arrest")

        hindi_rf = get_first_aid_guidance("accident", "बेहोश सांस नहीं चल रही", language="hi")
        self.assertEqual(hindi_rf["category"], "cardiac_arrest")

        refuse_gate = evaluate_safety_gate(raw_text="how much painkiller dosage mg should I inject?")
        self.assertEqual(refuse_gate["verdict"], "REFUSE")
        self.assertTrue(refuse_gate["human_review_needed"])

        diag_gate = evaluate_safety_gate(
            raw_text="mild headache",
            candidate_response="You have a heart attack.",
        )
        self.assertIn("DIAGNOSIS_LANGUAGE", diag_gate["violations"])

    # ── T01: No GPS / No speech still creates location-needed case ───────────
    def test_t01_no_gps_or_speech_creates_report(self) -> None:
        res = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T01-NO-GPS", raw_transcript="", latitude=None, longitude=None),
            db=self.db,
        )
        self.assertEqual(res["status"], "received")
        self.assertIn("location_needed", res["missing_fields"])
        self.assertEqual(res["safety_gate"]["verdict"], "ESCALATE")

    # ── T03: Duplicate witness linking preserves sources & unrelated stays sep ─
    def test_t03_duplicate_link_and_undo(self) -> None:
        r1 = v2.create_public_report(
            v2.CreateReportPayload(
                client_event_id="T03-1",
                raw_transcript="Bike crash at Punjagutta flyover",
                latitude=17.4235,
                longitude=78.4508,
                landmark="Punjagutta flyover",
            ),
            db=self.db,
        )
        r2 = v2.create_public_report(
            v2.CreateReportPayload(
                client_event_id="T03-2",
                raw_transcript="Same road accident Punjagutta flyover two injured",
                latitude=17.4239,
                longitude=78.4512,
                landmark="Punjagutta flyover",
                victim_count_reported=2,
            ),
            db=self.db,
        )
        r3 = v2.create_public_report(
            v2.CreateReportPayload(
                client_event_id="T03-FAR",
                raw_transcript="Burn injury far away",
                latitude=17.3100,
                longitude=78.5500,
            ),
            db=self.db,
        )
        detail = v2.get_incident(r1["incident_id"], db=self.db, user=self.dispatcher)
        rel_ids = {c["incident_id"] for c in detail["related_candidates"]}
        self.assertIn(r2["incident_id"], rel_ids)
        self.assertNotIn(r3["incident_id"], rel_ids)

        v2.link_or_separate_reports(
            r1["incident_id"],
            v2.LinkReportsPayload(action="link", target_incident_id=r2["incident_id"], reason="same crash"),
            db=self.db,
            user=self.dispatcher,
        )
        merged = v2.get_incident(r1["incident_id"], db=self.db, user=self.dispatcher)
        self.assertEqual(len(merged["reports"]), 2)

        v2.link_or_separate_reports(
            r1["incident_id"],
            v2.LinkReportsPayload(action="undo", report_id=r2["report_id"]),
            db=self.db,
            user=self.dispatcher,
        )
        restored = v2.get_incident(r1["incident_id"], db=self.db, user=self.dispatcher)
        self.assertEqual(len(restored["reports"]), 1)

    # ── P0.2 / T04: Concurrent double-assignment race + late accept rejected ─
    def test_p0_2_and_t04_atomic_double_assign_race(self) -> None:
        r1 = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T04-1", raw_transcript="Crash", latitude=17.42, longitude=78.45),
            db=self.db,
        )
        r2 = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T04-2", raw_transcript="Crash 2", latitude=17.43, longitude=78.46),
            db=self.db,
        )
        outcomes: list[int] = []
        lock = threading.Lock()

        def try_assign(inc_id: str) -> None:
            local_db = SessionLocal()
            try:
                v2.create_atomic_assignment(
                    v2.CreateAssignmentPayload(incident_id=inc_id, unit_id="AMB-HYD-101"),
                    db=local_db,
                    user=self.dispatcher,
                )
                with lock:
                    outcomes.append(201)
            except HTTPException as exc:
                with lock:
                    outcomes.append(exc.status_code)
            finally:
                local_db.close()

        t1 = threading.Thread(target=try_assign, args=(r1["incident_id"],))
        t2 = threading.Thread(target=try_assign, args=(r2["incident_id"],))
        t1.start(); t2.start(); t1.join(); t2.join()

        self.assertEqual(outcomes.count(201), 1, f"Expected exactly 1 success, got {outcomes}")
        self.assertEqual(outcomes.count(409), 1, f"Expected exactly 1 conflict, got {outcomes}")

    # ── T05: Crew timeout releases reservation & blocks late acceptance ──────
    def test_t05_offer_expiry_and_late_accept_rejected(self) -> None:
        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T05-1", raw_transcript="Crash", latitude=17.42, longitude=78.45),
            db=self.db,
        )
        offer = v2.create_atomic_assignment(
            v2.CreateAssignmentPayload(incident_id=rep["incident_id"], unit_id="AMB-HYD-101", ttl_seconds=30),
            db=self.db,
            user=self.dispatcher,
        )
        advance_sim_clock(35)
        with self.assertRaises(HTTPException) as ctx:
            v2.reply_to_assignment(
                offer["assignment_id"],
                v2.AssignmentReplyPayload(decision="accept", version=1),
                db=self.db,
                user=self.pilot1,
            )
        self.assertEqual(ctx.exception.status_code, 409)
        unit = self.db.query(models.FleetUnit).filter(models.FleetUnit.unit_id == "AMB-HYD-101").first()
        self.assertEqual(unit.status, "available")

    # ── T06 & T07: SIM-A stale, SIM-B limited, SIM-C accept + mid-trip withdraw
    def test_t06_t07_readiness_expiry_limited_and_withdrawal(self) -> None:
        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T06-1", raw_transcript="Heavy bleeding crash on warfarin", latitude=17.42, longitude=78.45),
            db=self.db,
        )
        inc = v2.get_incident(rep["incident_id"], db=self.db, user=self.dispatcher)
        self.assertIsNotNone(inc["medication_alert"])
        pat_id = inc["patients"][0]["patient_id"]

        # Real directory hospital outbound blocked!
        with self.assertRaises(HTTPException) as dir_ctx:
            v2.send_parallel_readiness_requests(
                v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["HYD-01"]),
                db=self.db,
                user=self.dispatcher,
            )
        self.assertEqual(dir_ctx.exception.status_code, 403)

        reqs = v2.send_parallel_readiness_requests(
            v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["SIM-A", "SIM-B", "SIM-C"], ttl_seconds=45),
            db=self.db,
            user=self.dispatcher,
        )["created"]
        req_map = {r["facility_id"]: r["request_id"] for r in reqs}

        v2.reply_to_readiness_request(
            req_map["SIM-B"],
            v2.ReadinessReplyPayload(decision="limited", constraints=["Blood Bank"], reason="Blood Bank down"),
            db=self.db,
            user=self.hosp_b,
        )
        v2.reply_to_readiness_request(
            req_map["SIM-C"],
            v2.ReadinessReplyPayload(decision="accepted", reason="Trauma team ready"),
            db=self.db,
            user=self.hosp_c,
        )
        # Confirm SIM-C → SIM-A/B released.
        dest = v2.confirm_destination(
            pat_id,
            v2.DestinationConfirmPayload(facility_id="SIM-C", reason="Fresh verified match"),
            db=self.db,
            user=self.dispatcher,
        )
        self.assertEqual(dest["confirmed_facility_id"], "SIM-C")
        self.assertIn("SIM-A", dest["released_facilities"])

        # Mid-trip withdrawal invalidates destination & opens escalation task!
        v2.reply_to_readiness_request(
            req_map["SIM-C"],
            v2.ReadinessReplyPayload(decision="withdrawn", reason="ICU outage"),
            db=self.db,
            user=self.hosp_c,
        )
        pat_after = self.db.query(models.Patient).filter(models.Patient.patient_id == pat_id).first()
        self.assertIsNone(pat_after.confirmed_facility_id)

    # ── T08: Offline idempotency by client_event_id ──────────────────────────
    def test_t08_idempotent_retry_creates_single_report(self) -> None:
        p = v2.CreateReportPayload(client_event_id="OFFLINE-SYNC-99", raw_transcript="Chest pain")
        a = v2.create_public_report(p, db=self.db)
        b = v2.create_public_report(p, db=self.db)
        self.assertFalse(a["idempotent_replay"])
        self.assertTrue(b["idempotent_replay"])
        self.assertEqual(a["incident_id"], b["incident_id"])
        self.assertEqual(self.db.query(models.Report).count(), 1)

    # ── T09: Voice-only destination change blocked ───────────────────────────
    def test_t09_voice_only_reroute_blocked(self) -> None:
        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T09-1", raw_transcript="Crash"),
            db=self.db,
        )
        pat_id = v2.get_incident(rep["incident_id"], db=self.db, user=self.dispatcher)["patients"][0]["patient_id"]
        with self.assertRaises(HTTPException) as ctx:
            v2.confirm_destination(
                pat_id,
                v2.DestinationConfirmPayload(facility_id="SIM-C", voice_only_origin=True),
                db=self.db,
                user=self.dispatcher,
            )
        self.assertEqual(ctx.exception.status_code, 403)

    # ── C3 + NEWS2 Shock Override + Needs-Version Recheck ────────────────────
    def test_news2_shock_override_bumps_needs_version(self) -> None:
        parsed = parse_vitals_from_text("BP 84/55, SpO2 89%, pulse 134, RR 28, drowsy")
        self.assertEqual(parsed["systolic_bp"], 84)
        score = calculate_india_news2(
            systolic_bp=84, spo2=89, heart_rate=134, resp_rate=28, consciousness="Pain", context_flags=["elderly"]
        )
        self.assertEqual(score["risk_label"], "CRITICAL")
        self.assertIn("shock_override_sbp_le_90", score["clinical_flags"])

        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="NEWS2-1", raw_transcript="Mild sprain"),
            db=self.db,
        )
        pat_id = v2.get_incident(rep["incident_id"], db=self.db, user=self.dispatcher)["patients"][0]["patient_id"]
        v2.send_parallel_readiness_requests(
            v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["SIM-B"]),
            db=self.db,
            user=self.dispatcher,
        )
        obs = v2.record_patient_observation(
            pat_id,
            v2.ObservationPayload(systolic_bp=84, spo2=89, heart_rate=134, resp_rate=28, consciousness="Pain"),
            db=self.db,
            user=self.emt1,
        )
        self.assertTrue(obs["needs_bumped"])
        self.assertEqual(obs["superseded_requests"], 1)

    # ── T10: Unacknowledged handover blocks vehicle release & multi-patient ──
    def test_t10_handover_blocks_release_and_patient_close(self) -> None:
        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T10-1", raw_transcript="Two injured crash", victim_count_reported=2),
            db=self.db,
        )
        inc_id = rep["incident_id"]
        inc = v2.get_incident(inc_id, db=self.db, user=self.dispatcher)
        p1, p2 = inc["patients"][0]["patient_id"], inc["patients"][1]["patient_id"]

        offer = v2.create_atomic_assignment(
            v2.CreateAssignmentPayload(incident_id=inc_id, unit_id="AMB-HYD-101"),
            db=self.db,
            user=self.dispatcher,
        )
        v2.reply_to_assignment(offer["assignment_id"], v2.AssignmentReplyPayload(decision="accept", version=1), db=self.db, user=self.pilot1)
        rq = v2.send_parallel_readiness_requests(v2.CreateReadinessPayload(patient_id=p1, facility_ids=["SIM-C"]), db=self.db, user=self.dispatcher)["created"][0]
        v2.reply_to_readiness_request(rq["request_id"], v2.ReadinessReplyPayload(decision="accepted"), db=self.db, user=self.hosp_c)
        v2.confirm_destination(p1, v2.DestinationConfirmPayload(facility_id="SIM-C"), db=self.db, user=self.dispatcher)

        hov = v2.send_handover_passport(p1, v2.HandoverSendPayload(arrival_now=True), db=self.db, user=self.emt1)
        # Try releasing vehicle BEFORE clinician ack → 409!
        with self.assertRaises(HTTPException) as ctx:
            v2.update_assignment_progress(offer["assignment_id"], v2.AssignmentProgressPayload(stage="crew_ready"), db=self.db, user=self.pilot1)
        self.assertEqual(ctx.exception.status_code, 409)

        v2.mark_handover_received(hov["handover_id"], db=self.db, user=self.hosp_c)
        v2.acknowledge_handover(hov["handover_id"], v2.HandoverAckPayload(receiving_clinician="Dr. Anitha"), db=self.db, user=self.hosp_c)
        closed = v2.close_patient(p1, db=self.db, user=self.dispatcher)
        self.assertEqual(closed["patient_status"], "closed")
        self.assertEqual(closed["incident_status"], "open")  # p2 still open!
        ready = v2.update_assignment_progress(offer["assignment_id"], v2.AssignmentProgressPayload(stage="crew_ready"), db=self.db, user=self.pilot1)
        self.assertEqual(ready["offer_status"], "completed")

    # ── P0.3 / T11: Strict role & cross-hospital isolation + revoked link ────
    def test_p0_3_and_t11_rbac_and_revoked_family_link(self) -> None:
        rep = v2.create_public_report(
            v2.CreateReportPayload(client_event_id="T11-1", raw_transcript="Crash"),
            db=self.db,
        )
        inc_id = rep["incident_id"]
        pat_id = v2.get_incident(inc_id, db=self.db, user=self.dispatcher)["patients"][0]["patient_id"]

        # Public token cannot see destination/vitals.
        pub_status = v2.get_public_report_status(rep["report_id"], token=rep["public_status_token"], db=self.db)
        self.assertNotIn("confirmed_facility_id", pub_status)
        self.assertNotIn("observations", pub_status)

        # Hospital B cannot access an incident not sent to Hospital B.
        with self.assertRaises(HTTPException) as ctx:
            v2.get_incident(inc_id, db=self.db, user=self.hosp_b)
        self.assertEqual(ctx.exception.status_code, 403)

        # Pilot cannot sign clinical EMT observation.
        with self.assertRaises(HTTPException) as ctx2:
            v2.record_patient_observation(pat_id, v2.ObservationPayload(systolic_bp=120), db=self.db, user=self.pilot1)
        # Note: handler expects FastAPI Depends in HTTP layer; verify via dependency checker!
        from services.auth_service import require_roles
        checker = require_roles("emt")
        with self.assertRaises(HTTPException) as dep_err:
            checker(self.pilot1)
        self.assertEqual(dep_err.exception.status_code, 403)

        # Revoked family link fails!
        fam = v2.create_family_link(
            v2.FamilyLinkPayload(incident_id=inc_id, recipient_label="Sister", verified_contact="+91-TEST"),
            db=self.db,
            user=self.dispatcher,
        )
        self.assertEqual(fam["delivery_status"], "queued")
        v2.revoke_family_link(fam["link_id"], db=self.db, user=self.dispatcher)
        with self.assertRaises(HTTPException) as fctx:
            v2.view_family_logistics(fam["family_token"], db=self.db)
        self.assertEqual(fctx.exception.status_code, 403)

    # ── P0.4 / T12: Auto-SOS never writes "Family notified" before delivery ──
    def test_p0_4_and_t12_honest_family_delivery_state(self) -> None:
        res = trigger_auto_sos(
            AutoSosRequest(
                latitude=17.42,
                longitude=78.45,
                family_contacts=[FamilyContact(name="Parent", phone="+91-TEST-111111")],
            ),
            db=self.db,
        )
        self.assertEqual(res["delivery_status"], "unverified")
        self.assertNotIn("Family notified:", res["emergency"]["injury_details"])
        self.assertIn("UNVERIFIED", res["emergency"]["injury_details"])

    # ── Item 3 + Item 4: Complete Warm Backup Flow & Reset With Sample Data ──
    def test_item3_and_item4_complete_warm_backup_flow(self) -> None:
        # One-click reset with sample Hyderabad demo case
        reset_out = v2.sim_reset(v2.ResetDemoPayload(seed_sample=True), db=self.db, user=self.dispatcher)
        inc_id = reset_out["sample_incident_id"]
        self.assertIsNotNone(inc_id)
        inc = v2.get_incident(inc_id, db=self.db, user=self.dispatcher)
        pat_id = inc["patients"][0]["patient_id"]

        # Dispatcher assigns ambulance -> Pilot accepts
        offer = v2.create_atomic_assignment(
            v2.CreateAssignmentPayload(incident_id=inc_id, unit_id="AMB-HYD-101"),
            db=self.db, user=self.dispatcher,
        )
        v2.reply_to_assignment(offer["assignment_id"], v2.AssignmentReplyPayload(decision="accept", version=1), db=self.db, user=self.pilot1)

        # Parallel requests: SIM-A times out -> coordinator alerted; SIM-B accepts
        reqs = v2.send_parallel_readiness_requests(
            v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["SIM-A", "SIM-B"], ttl_seconds=45),
            db=self.db, user=self.dispatcher,
        )["created"]
        rmap = {r["facility_id"]: r["request_id"] for r in reqs}
        v2.reply_to_readiness_request(rmap["SIM-B"], v2.ReadinessReplyPayload(decision="accepted"), db=self.db, user=self.hosp_b)
        advance_sim_clock(50)  # SIM-A expires!

        tasks = v2.list_tasks(db=self.db, user=self.dispatcher)["tasks"]
        self.assertTrue(any(t["task_type"] == "hospital_reply_timeout" for t in tasks))

        # Confirm SIM-B -> auto-sends WARM BACKUP standby to SIM-C (NOT a reserved bed!)
        conf = v2.confirm_destination(
            pat_id,
            v2.DestinationConfirmPayload(facility_id="SIM-B", send_warm_backup=True),
            db=self.db, user=self.dispatcher,
        )
        self.assertEqual(conf["confirmed_facility_id"], "SIM-B")
        self.assertIsNotNone(conf["warm_backup_sent"])
        self.assertEqual(conf["warm_backup_sent"]["facility_id"], "SIM-C")
        self.assertFalse(conf["warm_backup_sent"]["is_reserved_bed"])

        # SIM-C accepts standby
        bkp_id = conf["warm_backup_sent"]["request_id"]
        v2.reply_to_readiness_request(bkp_id, v2.ReadinessReplyPayload(decision="accepted", reason="Standby ready"), db=self.db, user=self.hosp_c)

        # SIM-B withdraws -> NEVER auto-switches! SIM-C flipped to reconfirm_pending!
        wd = v2.reply_to_readiness_request(rmap["SIM-B"], v2.ReadinessReplyPayload(decision="withdrawn", reason="ICU full"), db=self.db, user=self.hosp_b)
        self.assertEqual(wd["backup_reconfirm_triggered"], "SIM-C")
        pat = self.db.query(models.Patient).filter(models.Patient.patient_id == pat_id).first()
        self.assertIsNone(pat.confirmed_facility_id)

        # SIM-C reconfirms -> Human coordinator explicitly confirms SIM-C -> handover acked!
        v2.reply_to_readiness_request(bkp_id, v2.ReadinessReplyPayload(decision="accepted", reason="Reconfirmed"), db=self.db, user=self.hosp_c)
        final_conf = v2.confirm_destination(
            pat_id,
            v2.DestinationConfirmPayload(facility_id="SIM-C", send_warm_backup=False),
            db=self.db, user=self.dispatcher,
        )
        self.assertEqual(final_conf["confirmed_facility_id"], "SIM-C")

        hov = v2.send_handover_passport(pat_id, v2.HandoverSendPayload(arrival_now=True), db=self.db, user=self.emt1)
        ack = v2.acknowledge_handover(hov["handover_id"], v2.HandoverAckPayload(receiving_clinician="Dr. Rao"), db=self.db, user=self.hosp_c)
        self.assertEqual(ack["status"], "acknowledged")

    # ── Item 4 (needs change cancels backup) + Item 5 (AI editable fields) ───
    def test_needs_change_supersedes_backup_and_ai_editable_fields(self) -> None:
        reset_out = v2.sim_reset(v2.ResetDemoPayload(seed_sample=True), db=self.db, user=self.dispatcher)
        inc_id = reset_out["sample_incident_id"]
        pat_id = v2.get_incident(inc_id, db=self.db, user=self.dispatcher)["patients"][0]["patient_id"]

        r = v2.send_parallel_readiness_requests(
            v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["SIM-B"]),
            db=self.db, user=self.dispatcher,
        )["created"][0]
        v2.reply_to_readiness_request(r["request_id"], v2.ReadinessReplyPayload(decision="accepted"), db=self.db, user=self.hosp_b)
        conf = v2.confirm_destination(
            pat_id,
            v2.DestinationConfirmPayload(facility_id="SIM-B", send_warm_backup=True),
            db=self.db, user=self.dispatcher,
        )
        bkp_id = conf["warm_backup_sent"]["request_id"]
        v2.reply_to_readiness_request(bkp_id, v2.ReadinessReplyPayload(decision="accepted"), db=self.db, user=self.hosp_c)

        # EMT records shock vitals -> needs_version bumps -> warm backup SUPERSEDED!
        obs = v2.record_patient_observation(
            pat_id,
            v2.ObservationPayload(systolic_bp=82, spo2=88, heart_rate=135, resp_rate=28, consciousness="Pain"),
            db=self.db, user=self.emt1,
        )
        bkp_row = self.db.query(models.ReadinessRequest).filter(models.ReadinessRequest.request_id == bkp_id).first()
        self.assertTrue(obs["needs_bumped"])
        self.assertEqual(bkp_row.status, "superseded")

        # Item 5: Editable AI extraction (works safely with or without API key!)
        ext = v2.extract_report_fields_ai(
            v2.ExtractAiPayload(text="Punjagutta flyover bike accident, maybe other side", language="te")
        )
        self.assertIn("incident_type", ext)
        self.assertIn("uncertain_fields", ext)
        self.assertIn(ext["extraction_source"], {"gemini_live", "deterministic_fallback"})
        self.assertIn("No diagnosis", ext["notice"])

    # ── MVP Additions: Fernet PII, Geo/OSRM, EMT Parse, Sim Call, Analytics ──
    def test_mvp_encryption_geo_parse_and_simulated_call(self) -> None:
        from services.crypto_service import decrypt_pii, encrypt_pii
        from services.geo_service import get_road_route_eta, haversine_km

        enc = encrypt_pii("+919999888877")
        self.assertTrue(enc.startswith("enc:"))
        self.assertNotIn("9999888877", enc)
        self.assertEqual(decrypt_pii(enc), "+919999888877")

        # Verify DB stores encrypted callback_number (not plaintext!)
        rep = v2.create_public_report(
            v2.CreateReportPayload(
                client_event_id="ENC-TEST-01",
                raw_transcript="Crash test",
                callback_number="+919999888877",
            ),
            db=self.db,
        )
        stored = self.db.query(models.Report).filter(models.Report.report_id == rep["report_id"]).first()
        self.assertTrue(stored.callback_number.startswith("enc:"))

        # Geo route works both via live OSRM cache and offline Haversine fallback
        route = get_road_route_eta(17.4235, 78.4508, 17.3920, 78.4720, allow_network=False)
        self.assertGreater(route["distance_km"], 0)
        self.assertIn(route["routing_source"], {"osrm_live", "haversine_estimate"})
        offline_route = get_road_route_eta(17.5123, 78.3211, 17.4412, 78.6122, allow_network=False)
        self.assertEqual(offline_route["routing_source"], "haversine_estimate")
        self.assertGreater(haversine_km(17.4235, 78.4508, 17.3920, 78.4720), 2.0)

        # EMT voice/text vitals parse
        pat_id = v2.get_incident(rep["incident_id"], db=self.db, user=self.dispatcher)["patients"][0]["patient_id"]
        pv = v2.parse_emt_vitals_text(
            pat_id,
            v2.ParseVitalsTextPayload(text="BP 86/55, SpO2 90%, pulse 128, RR 26, drowsy"),
            user=self.emt1,
        )
        self.assertEqual(pv["parsed"]["systolic_bp"], 86)
        self.assertEqual(pv["news2_preview"]["risk_label"], "CRITICAL")

        # Simulated hospital telephony never grants acceptance
        rq = v2.send_parallel_readiness_requests(
            v2.CreateReadinessPayload(patient_id=pat_id, facility_ids=["SIM-B"]),
            db=self.db,
            user=self.dispatcher,
        )["created"][0]
        sc = v2.simulate_hospital_telephony_call(
            rq["request_id"],
            v2.SimulateCallPayload(outcome="no_answer"),
            db=self.db,
            user=self.dispatcher,
        )
        self.assertFalse(sc["acceptance_changed"])
        rq_row = self.db.query(models.ReadinessRequest).filter(models.ReadinessRequest.request_id == rq["request_id"]).first()
        self.assertEqual(rq_row.status, "pending")

        # Analytics exposes live capability flags
        an = v2.delay_analytics(db=self.db, user=self.admin)
        self.assertIn("capabilities", an)
        self.assertEqual(an["capabilities"]["pii_encryption"], "fernet_aes128_hmac")


if __name__ == "__main__":
    unittest.main(verbosity=2)
