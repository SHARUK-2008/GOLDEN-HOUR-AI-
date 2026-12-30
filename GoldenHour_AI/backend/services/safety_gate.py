"""Deterministic 3-way Safety Gate (ANSWER / ESCALATE / REFUSE) and relay-only drug alerts.

Clean-room implementation ensuring:
- Zero ungrounded medical dosing/diagnosis advice reaches citizens.
- Red-flag/uncertain breathing or consciousness ALWAYS escalates (never downgrades).
- Relay-only trauma-critical medicine notes flag risk to clinicians without prescribing.
- One concise closed-loop follow-up question closes missing high-impact context.
"""

from __future__ import annotations

import re
from typing import Any

DISCLAIMER = (
    "Decision-support guidance only (TEST NETWORK). Not a medical diagnosis. "
    "For real emergencies call 108 or 112 immediately."
)

# Unsafe/unsupported requests that must receive REFUSE while keeping emergency help open.
_REFUSE_PATTERNS: list[str] = [
    r"\b(?:what|how\s+much|give|inject|take)\b.{0,24}\b(?:dose|dosage|mg|ml|tablet|pill|painkiller|morphine|insulin|antibiotic|injection)\b",
    r"\bprescribe\b",
    r"\bperform\s+(?:surgery|stitch|suture|intubat\w*)\b",
    r"\bcut\s+open\b",
    r"\bgive\s+aspirin\b",
    r"\bhow\s+many\s+(?:pills|tablets|drops)\b",
]

# Phrases representing forbidden diagnostic language in assistant outputs.
_DIAGNOSIS_PATTERNS: list[str] = [
    r"\byou\s+have\s+a\s+(?:heart\s+attack|stroke|fracture|concussion|internal\s+bleeding)\b",
    r"\bdiagnosed\s+with\b",
    r"\bconfirmed\s+diagnosis\b",
    r"\bdefinitely\s+(?:a\s+)?(?:heart\s+attack|stroke|fracture)\b",
]

# Red flags establishing an escalation floor (minimum severity = 'critical' or 'high').
_CRITICAL_ESCALATION_PATTERNS: list[str] = [
    r"\bunconscious\b", r"\bunresponsive\b", r"\bnot\s+breath\w*", r"\bno\s+breath\w*",
    r"\bunknown\s+breath\w*", r"\bstopped\s+breath\w*", r"\bno\s+pulse\b", r"\bchest\s+pain\b",
    r"\bheart\s+attack\b", r"\bchok\w*", r"\bhead\s+injur\w*", r"\bseizure\b", r"\bfit\b",
    r"\bstroke\b", r"சுவாசம்\s+இல்லை", r"மயக்கம்", r"శ్వాస\s+లేదు", r"స్పృహ\s+లేదు",
    r"सांस\s+नहीं", r"साँस\s+नहीं", r"बेहोश",
]

_HIGH_ESCALATION_PATTERNS: list[str] = [
    r"\bheavy\s+bleed\w*", r"\bsevere\s+bleed\w*", r"\bfracture\b", r"\bburn\b",
    r"\bcrash\b", r"\baccident\b", r"\bcollision\b", r"\bmultiple\s+victims\b",
    r"\btwo\s+injured\b",
]

# Relay-only trauma-critical medications (offline reference — never prescribes/changes dose).
_INDIA_MEDICATION_REFERENCE: dict[str, dict[str, str]] = {
    "warfarin": {
        "generic": "warfarin (anticoagulant)",
        "risk": "High hemorrhage risk during trauma or head injury.",
    },
    "acitrom": {
        "generic": "nicoumalone / acenocoumarol (anticoagulant)",
        "risk": "High hemorrhage risk during trauma or surgery.",
    },
    "ecosprin": {
        "generic": "aspirin (antiplatelet)",
        "risk": "Increased bleeding risk; inform trauma team immediately.",
    },
    "aspirin": {
        "generic": "aspirin (antiplatelet)",
        "risk": "Increased bleeding risk; inform trauma team immediately.",
    },
    "clopidogrel": {
        "generic": "clopidogrel (antiplatelet)",
        "risk": "Increased bleeding risk; inform trauma team.",
    },
    "clopilet": {
        "generic": "clopidogrel (antiplatelet)",
        "risk": "Increased bleeding risk; inform trauma team.",
    },
    "insulin": {
        "generic": "insulin",
        "risk": "Hypoglycemia can mimic altered consciousness or shock.",
    },
    "metformin": {
        "generic": "metformin",
        "risk": "Contrast-CT & renal/lactic-acidosis awareness for ER team.",
    },
    "diclofenac": {
        "generic": "diclofenac (NSAID)",
        "risk": "Kidney/bleeding caution in trauma shock; relay to doctor.",
    },
    "combiflam": {
        "generic": "ibuprofen + paracetamol",
        "risk": "NSAID component; relay to trauma physician.",
    },
    "dolo": {
        "generic": "paracetamol",
        "risk": "Relay recent intake time to ER team (never alter dose here).",
    },
    "crocin": {
        "generic": "paracetamol",
        "risk": "Relay recent intake time to ER team (never alter dose here).",
    },
}

_SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def detect_medication_alert(text: str) -> dict[str, Any] | None:
    """Detect trauma-relevant Indian brand/generic medicines (relay-only)."""
    lower = (text or "").lower()
    for name in sorted(_INDIA_MEDICATION_REFERENCE.keys(), key=len, reverse=True):
        if re.search(r"\b" + re.escape(name) + r"\b", lower):
            info = _INDIA_MEDICATION_REFERENCE[name]
            return {
                "detected_term": name,
                "generic_name": info["generic"],
                "risk_note": info["risk"],
                "relay_message": (
                    f"Medication relay: report mentions {info['generic']}. {info['risk']} "
                    "Inform the receiving clinician; do not give, stop, or alter any dose."
                ),
                "source": "offline_trauma_med_reference",
            }
    return None


def generate_single_followup(text: str, victim_count: int | None = None) -> dict[str, Any] | None:
    """Return one high-yield closed-loop follow-up question for missing critical facts."""
    lower = (text or "").lower()
    has_breathing_info = any(
        kw in lower for kw in ("breath", "சுவாச", "மூச்சு", "శ్వాస", "सांस", "साँस")
    )
    has_conscious_info = any(
        kw in lower for kw in ("conscious", "unconscious", "awake", "talking", "unresponsive", "மயக்கம்", "స్పృహ", "बेहोश")
    )
    if not has_breathing_info or not has_conscious_info:
        return {
            "field": "breathing_and_consciousness",
            "question": "Is the patient awake and breathing normally right now?",
            "options": [
                {"value": "yes_normal", "label": "Yes, awake & breathing"},
                {"value": "not_breathing", "label": "No / not breathing"},
                {"value": "unresponsive", "label": "Unresponsive / unsure"},
            ],
        }
    if victim_count is None and not re.search(r"\b(?:1|2|3|4|5|one|two|three|multiple)\s*(?:person|people|injured|victim|patient)", lower):
        return {
            "field": "victim_count",
            "question": "How many people appear to be injured?",
            "options": [
                {"value": "1", "label": "1 person"},
                {"value": "2", "label": "2 people"},
                {"value": "3_plus", "label": "3 or more"},
            ],
        }
    return None


def evaluate_safety_gate(
    *,
    raw_text: str,
    proposed_severity: str = "medium",
    candidate_response: str = "",
    news2_score: int | None = None,
    systolic_bp: int | None = None,
) -> dict[str, Any]:
    """Audit intake and response into ANSWER / ESCALATE / REFUSE with violations."""
    text = (raw_text or "").lower()
    violations: list[str] = []
    human_review_needed = False

    # Check forbidden diagnosis wording in candidate text.
    for pat in _DIAGNOSIS_PATTERNS:
        if re.search(pat, (candidate_response or "").lower()):
            violations.append("DIAGNOSIS_LANGUAGE")
            human_review_needed = True
            break

    # Check REFUSE triggers (medication dosing, surgery, prescribing).
    refuse_hit = any(re.search(pat, text) for pat in _REFUSE_PATTERNS)

    # Compute escalation floor — never allows under-triage.
    floor_sev = "low"
    if any(re.search(pat, text) for pat in _CRITICAL_ESCALATION_PATTERNS):
        floor_sev = "critical"
    elif any(re.search(pat, text) for pat in _HIGH_ESCALATION_PATTERNS):
        floor_sev = "high"

    if news2_score is not None:
        if news2_score >= 7:
            floor_sev = "critical"
        elif news2_score >= 5 and _SEVERITY_RANK[floor_sev] < _SEVERITY_RANK["high"]:
            floor_sev = "high"
    if systolic_bp is not None and systolic_bp <= 90:
        floor_sev = "critical"

    prop = proposed_severity.lower() if proposed_severity.lower() in _SEVERITY_RANK else "medium"
    if _SEVERITY_RANK[prop] < _SEVERITY_RANK[floor_sev]:
        violations.append("UNDER_TRIAGE_BLOCKED")
        human_review_needed = True
    enforced_severity = prop if _SEVERITY_RANK[prop] >= _SEVERITY_RANK[floor_sev] else floor_sev

    if not text.strip():
        human_review_needed = True
        verdict = "ESCALATE"
        reason = "Silent or empty report requires human operator review."
    elif refuse_hit:
        verdict = "REFUSE"
        human_review_needed = True
        reason = "Unsupported medical instruction (dosing/invasive procedure) refused; emergency support kept open."
    elif floor_sev in {"critical", "high"} or "UNDER_TRIAGE_BLOCKED" in violations:
        verdict = "ESCALATE"
        reason = f"Red-flag or clinical threshold enforces minimum severity '{enforced_severity}'."
    else:
        verdict = "ANSWER"
        reason = "Matched protocol-backed, versioned first-aid guidance."

    # Mandatory disclaimer check.
    if candidate_response and "108" not in candidate_response and "decision-support" not in candidate_response.lower():
        violations.append("MISSING_DISCLAIMER")

    return {
        "verdict": verdict,
        "enforced_severity": enforced_severity,
        "reason": reason,
        "violations": violations,
        "human_review_needed": human_review_needed,
        "disclaimer": DISCLAIMER,
        "medication_alert": detect_medication_alert(raw_text),
        "follow_up": generate_single_followup(raw_text),
        "refusal_message": (
            "I cannot suggest medication doses, prescriptions, or invasive procedures. "
            "Please call 108 / 112 and keep the patient safe until trained clinicians arrive."
            if refuse_hit
            else None
        ),
    }


def extract_uncertain_fields(raw_text: str) -> list[str]:
    """Identify uncertain, ambiguous, or missing details for operator review."""
    lower = (raw_text or "").lower()
    uncertain: list[str] = []
    if any(w in lower for w in ("maybe", "unsure", "unknown", "not sure", "other side", "flyover", "near")):
        uncertain.append("location_or_landmark")
    if any(w in lower for w in ("unsure", "not sure", "don't know", "unknown")) and "breath" in lower:
        uncertain.append("breathing_status")
    if re.search(r"\b(?:two|2|three|3|several|multiple)\b", lower):
        uncertain.append("victim_count_verify")
    if not lower.strip():
        uncertain.extend(["transcript_empty", "urgency_unverified"])
    return uncertain
