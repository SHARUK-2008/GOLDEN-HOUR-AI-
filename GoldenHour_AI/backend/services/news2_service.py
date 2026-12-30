"""Deterministic India-adapted NEWS2 clinical early-warning service.

Clean-room implementation of the Royal College of Physicians (UK) NEWS2 (2017)
scoring table with India-specific contextual advisories. Decision support only —
must be reviewed by local clinical leads before real-world patient use.
"""

from __future__ import annotations

import re
from typing import Any


def parse_vitals_from_text(text: str) -> dict[str, Any]:
    """Deterministically parse numeric vital signs from plain text with guards."""
    t = (text or "").lower()

    temp_c: float | None = None
    m = re.search(
        r"(?:temp(?:erature)?|fever)[^0-9]{0,15}(\d{2,3}(?:\.\d)?)\s*°?\s*([fc]|celsius|fahrenheit)?",
        t,
    )
    if m and re.search(r"pulse|heart|bp|blood|oxygen|spo2|breath|resp|saturat", m.group(0)):
        m = None
    if m and re.search(r"(?:room|water|weather|ambient)\s+temp", t[: m.start() + 12]):
        m = None
    if m is None:
        m = re.search(r"(\d{2,3}(?:\.\d)?)\s*°?\s*([fc])\b", t)
    if m:
        val = float(m.group(1))
        unit = (m.group(2) or "").lower()
        if unit.startswith("f") or val >= 90.0:
            temp_c = round((val - 32.0) * 5.0 / 9.0, 1)
        elif 30.0 <= val <= 45.0:
            temp_c = round(val, 1)

    spo2: int | None = None
    m = re.search(r"(?:spo2|o2|oxygen|saturat\w*)[^0-9]{0,12}(\d{2,3})\s*%?", t)
    if m:
        val = int(m.group(1))
        if 50 <= val <= 100:
            spo2 = val

    hr: int | None = None
    m = re.search(r"(?:pulse|hr|heart\s*rate)[^0-9]{0,12}(\d{2,3})", t)
    if m:
        val = int(m.group(1))
        if 20 <= val <= 250:
            hr = val

    rr: int | None = None
    m = re.search(r"(?:rr\b|resp(?:iratory)?(?:\s*rate)?|breaths?\s*(?:per\s*min)?)[^0-9]{0,15}(\d{1,2})", t)
    if m:
        val = int(m.group(1))
        if 4 <= val <= 60:
            rr = val

    sbp: int | None = None
    m = re.search(r"(?:bp|blood\s*pressure|systolic)[^0-9]{0,14}(\d{2,3})(?:\s*/\s*\d{2,3})?", t)
    if m is None:
        m = re.search(r"\b(\d{2,3})\s*/\s*\d{2,3}\b", t)
    if m:
        val = int(m.group(1))
        if 50 <= val <= 280:
            sbp = val

    consciousness = "Unknown"
    if any(p in t for p in ("unresponsive", "unconscious", "not waking", "no response")):
        consciousness = "Unresponsive"
    elif any(p in t for p in ("responds to pain", "avpu p", "pain only")):
        consciousness = "Pain"
    elif any(p in t for p in ("confused", "drowsy", "disoriented", "avpu v", "voice")):
        consciousness = "Voice"
    elif any(p in t for p in ("alert", "conscious", "awake", "talking normally", "avpu a")):
        consciousness = "Alert"

    assessed = sum(1 for v in (temp_c, spo2, hr, rr, sbp) if v is not None)
    return {
        "temp_c": temp_c,
        "spo2": spo2,
        "heart_rate": hr,
        "resp_rate": rr,
        "systolic_bp": sbp,
        "consciousness": consciousness,
        "vitals_extracted": assessed,
    }


def calculate_india_news2(
    *,
    resp_rate: int | None = None,
    spo2: int | None = None,
    temp_c: float | None = None,
    systolic_bp: int | None = None,
    heart_rate: int | None = None,
    consciousness: str = "Alert",
    context_flags: list[str] | None = None,
) -> dict[str, Any]:
    """Compute NEWS2 score with India context modifiers and hemodynamic shock override."""
    score = 0
    flags: list[str] = []
    india_mods: list[str] = []
    ctx = {c.strip().lower() for c in (context_flags or []) if c}

    if resp_rate is not None:
        if resp_rate <= 8 or resp_rate >= 25:
            score += 3
            flags.append(f"resp_rate_critical_{resp_rate}")
        elif 21 <= resp_rate <= 24:
            score += 2
        elif 9 <= resp_rate <= 11:
            score += 1

    if spo2 is not None:
        if spo2 <= 91:
            score += 3
            flags.append(f"spo2_critical_{spo2}")
        elif 92 <= spo2 <= 93:
            score += 2
            flags.append(f"spo2_low_{spo2}")
        elif 94 <= spo2 <= 95:
            score += 1
        if spo2 == 94:
            india_mods.append("MOHFW advisory: SpO2 94% warrants physician review")

    if temp_c is not None:
        if temp_c <= 35.0:
            score += 3
            flags.append("hypothermia")
        elif temp_c >= 39.1:
            score += 2
            flags.append(f"high_fever_{temp_c}c")
        elif temp_c >= 38.1 or temp_c <= 36.0:
            score += 1
        if temp_c >= 40.0 and "heat_wave" in ctx:
            flags.append("heat_stroke_risk")
            india_mods.append("Heat-wave modifier: possible heat stroke")

    if systolic_bp is not None:
        if systolic_bp <= 90 or systolic_bp >= 220:
            score += 3
            flags.append(f"sbp_critical_{systolic_bp}")
        elif 91 <= systolic_bp <= 100:
            score += 2
        elif 101 <= systolic_bp <= 110:
            score += 1

    if heart_rate is not None:
        if heart_rate <= 40 or heart_rate >= 131:
            score += 3
            flags.append(f"hr_critical_{heart_rate}")
        elif 111 <= heart_rate <= 130:
            score += 2
        elif 41 <= heart_rate <= 50 or 91 <= heart_rate <= 110:
            score += 1

    norm_avpu = (consciousness or "Unknown").strip().lower()
    if norm_avpu in {"voice", "pain", "unresponsive", "v", "p", "u"}:
        score += 3
        flags.append(f"altered_consciousness_{norm_avpu}")

    if score >= 7 or "heat_stroke_risk" in flags:
        escalation = "ER"
        risk_label = "CRITICAL"
    elif score >= 5:
        escalation = "ER"
        risk_label = "HIGH"
    elif score >= 1:
        escalation = "DOCTOR"
        risk_label = "MEDIUM" if score >= 3 else "LOW-MEDIUM"
    else:
        escalation = "WAIT"
        risk_label = "LOW"

    # Shock override: systolic BP <= 90 always mandates critical/ER escalation.
    if systolic_bp is not None and systolic_bp <= 90:
        escalation = "ER"
        risk_label = "CRITICAL"
        flags.append("shock_override_sbp_le_90")

    bump = False
    if "pregnant" in ctx:
        india_mods.append("Pregnancy modifier: escalate one tier")
        bump = True
    if "elderly" in ctx:
        india_mods.append("Elderly (>=70) modifier: escalate one tier")
        bump = True
    if bump:
        if escalation == "WAIT":
            escalation = "DOCTOR"
        elif escalation == "DOCTOR":
            escalation = "ER"

    measured_count = sum(1 for v in (resp_rate, spo2, temp_c, systolic_bp, heart_rate) if v is not None)
    if norm_avpu in {"alert", "voice", "pain", "unresponsive", "a", "v", "p", "u"}:
        measured_count += 1

    confidence = "HIGH" if measured_count >= 5 else "MEDIUM" if measured_count >= 3 else "LOW (partial vitals)"
    return {
        "news2_score": score,
        "risk_label": risk_label,
        "recommended_escalation": escalation,
        "clinical_flags": flags,
        "india_modifiers": india_mods,
        "vitals_assessed": measured_count,
        "confidence": confidence,
        "standard": "NEWS2_RCP_UK_2017_India_adapted_decision_support",
        "suggested_capabilities": _capabilities_from_score(escalation, flags, spo2),
    }


def _capabilities_from_score(escalation: str, flags: list[str], spo2: int | None) -> list[str]:
    caps: list[str] = []
    if escalation == "ER":
        caps.append("ICU")
    if any("sbp_critical" in f or "shock_override" in f for f in flags):
        caps.extend(["Blood Bank", "Trauma OT"])
    if (spo2 is not None and spo2 <= 93) or any("resp_rate_critical" in f for f in flags):
        caps.append("Ventilator")
    if any("altered_consciousness" in f for f in flags):
        caps.append("CT Scan")
    return sorted(set(caps))
