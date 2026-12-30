"""Clean-room HMAC-SHA256 session tokens and role/org/case authorization.

Zero external dependencies (uses Python stdlib only). Demo accounts are clearly
labeled as test credentials and never replace production SSO/IdP systems.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header, HTTPException, status

SECRET_KEY = os.getenv("GOLDENHOUR_SECRET", "goldenhour-hyderabad-test-secret-change-in-prod").encode("utf-8")
DEFAULT_TTL_SECONDS = 60 * 60 * 6  # 6 hours demo session window


@dataclass(frozen=True)
class DemoUser:
    user_id: str
    display_name: str
    role: str  # dispatcher | pilot | emt | hospital | admin
    org_id: str
    pin: str
    unit_id: str | None = None
    facility_id: str | None = None


DEMO_USERS: dict[str, DemoUser] = {
    "bystander1": DemoUser(
        user_id="USR-BYST-01",
        display_name="Suresh (Test Bystander)",
        role="bystander",
        org_id="PUBLIC",
        pin="0000",
    ),
    "dispatcher1": DemoUser(
        user_id="USR-DISP-01",
        display_name="Ramesh (Test Dispatcher)",
        role="dispatcher",
        org_id="CMD-HYD",
        pin="1122",
    ),
    "pilot1": DemoUser(
        user_id="USR-PILOT-101",
        display_name="Kiran (Pilot · AMB-HYD-101)",
        role="pilot",
        org_id="AMB-HYD-101",
        unit_id="AMB-HYD-101",
        pin="2201",
    ),
    "emt1": DemoUser(
        user_id="USR-EMT-101",
        display_name="Ananya (EMT · AMB-HYD-101)",
        role="emt",
        org_id="AMB-HYD-101",
        unit_id="AMB-HYD-101",
        pin="2202",
    ),
    "pilot2": DemoUser(
        user_id="USR-PILOT-102",
        display_name="Mahesh (Pilot · AMB-HYD-102)",
        role="pilot",
        org_id="AMB-HYD-102",
        unit_id="AMB-HYD-102",
        pin="2203",
    ),
    "emt2": DemoUser(
        user_id="USR-EMT-102",
        display_name="Priya (EMT · AMB-HYD-102)",
        role="emt",
        org_id="AMB-HYD-102",
        unit_id="AMB-HYD-102",
        pin="2204",
    ),
    "pilot3": DemoUser(
        user_id="USR-PILOT-103",
        display_name="Ravi (Pilot · AMB-HYD-103)",
        role="pilot",
        org_id="AMB-HYD-103",
        unit_id="AMB-HYD-103",
        pin="2205",
    ),
    "emt3": DemoUser(
        user_id="USR-EMT-103",
        display_name="Kavya (EMT · AMB-HYD-103)",
        role="emt",
        org_id="AMB-HYD-103",
        unit_id="AMB-HYD-103",
        pin="2206",
    ),
    "hosp_a": DemoUser(
        user_id="USR-HOSP-SIM-A",
        display_name="SIM-A Coordinator (North Response)",
        role="hospital",
        org_id="SIM-A",
        facility_id="SIM-A",
        pin="3301",
    ),
    "hosp_b": DemoUser(
        user_id="USR-HOSP-SIM-B",
        display_name="SIM-B Clinician (West Trauma)",
        role="hospital",
        org_id="SIM-B",
        facility_id="SIM-B",
        pin="3302",
    ),
    "hosp_c": DemoUser(
        user_id="USR-HOSP-SIM-C",
        display_name="SIM-C Clinician (Central Medical)",
        role="hospital",
        org_id="SIM-C",
        facility_id="SIM-C",
        pin="3303",
    ),
    "admin1": DemoUser(
        user_id="USR-ADMIN-01",
        display_name="Shwetha (Test Network Admin)",
        role="admin",
        org_id="CMD-HYD",
        pin="9900",
    ),
}


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    pad = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + pad)


def sign_token(payload: dict[str, Any], ttl_seconds: int = DEFAULT_TTL_SECONDS) -> str:
    """Create an HMAC-SHA256 signed compact token."""
    body = dict(payload)
    body["iat"] = int(time.time())
    body["exp"] = int(time.time()) + ttl_seconds
    raw_json = json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
    data = _b64url_encode(raw_json)
    sig = hmac.new(SECRET_KEY, data.encode("ascii"), hashlib.sha256).digest()
    return f"{data}.{_b64url_encode(sig)}"


def verify_token(token: str) -> dict[str, Any]:
    """Verify HMAC signature and expiry; raise HTTP 401 if invalid or expired."""
    if not token or "." not in token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")
    data, sig_b64 = token.split(".", 1)
    expected = hmac.new(SECRET_KEY, data.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64url_encode(expected), sig_b64):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token signature verification failed.")
    try:
        payload = json.loads(_b64url_decode(data).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token payload.") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token has expired.")
    return payload


def authenticate_demo_user(username: str, pin: str) -> dict[str, Any]:
    """Authenticate a seeded test-network staff account."""
    user = DEMO_USERS.get((username or "").strip().lower())
    if user is None or not hmac.compare_digest(user.pin, (pin or "").strip()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid test credentials.")
    claims = {
        "sub": user.user_id,
        "username": username.strip().lower(),
        "display_name": user.display_name,
        "role": user.role,
        "org_id": user.org_id,
        "unit_id": user.unit_id,
        "facility_id": user.facility_id,
        "scope": "staff",
    }
    return {"access_token": sign_token(claims), "token_type": "bearer", "user": claims}


def hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_public_status_token(report_id: str, incident_id: str) -> str:
    return sign_token(
        {"scope": "public_status", "report_id": report_id, "incident_id": incident_id, "role": "public"},
        ttl_seconds=60 * 60 * 4,
    )


def issue_family_token(link_id: str, incident_id: str, ttl_seconds: int = 60 * 60 * 6) -> str:
    return sign_token(
        {"scope": "family_logistics", "link_id": link_id, "incident_id": incident_id, "role": "family"},
        ttl_seconds=ttl_seconds,
    )


def get_current_staff(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Extract and validate a staff Bearer token from the Authorization header."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff Bearer token required.",
        )
    raw = authorization.split(" ", 1)[1].strip()
    claims = verify_token(raw)
    if claims.get("scope") != "staff":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public or family tokens cannot access staff endpoints.",
        )
    return claims


def require_roles(*allowed_roles: str):
    """Build a FastAPI dependency restricting an endpoint to specified staff roles."""
    allowed = set(allowed_roles)

    def _checker(user: dict[str, Any] = Depends(get_current_staff)) -> dict[str, Any]:
        if user.get("role") not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.get('role')}' is not authorized for this action. Required: {sorted(allowed)}.",
            )
        return user

    return _checker


def list_demo_accounts_public() -> list[dict[str, Any]]:
    """List test-network role accounts for the demo switcher (clearly labeled test-only)."""
    return [
        {
            "username": uname,
            "display_name": u.display_name,
            "role": u.role,
            "org_id": u.org_id,
            "unit_id": u.unit_id,
            "facility_id": u.facility_id,
            "test_pin": u.pin,
            "note": "TEST NETWORK ONLY — not production credentials",
        }
        for uname, u in DEMO_USERS.items()
    ]
