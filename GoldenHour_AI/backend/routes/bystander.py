from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Emergency
from schemas import (
    AutoSosRequest,
    BystanderReportResponse,
    BystanderTextReportRequest,
    EmergencyResponse,
    FirstAidGuidance,
    SupportedLanguage,
    TtsRequest,
)
from services.ai_service import (
    extract_emergency_details,
    synthesize_speech,
    transcribe_audio,
)
from services.first_aid_service import get_first_aid_guidance

router = APIRouter(prefix="/bystander", tags=["Bystander"])


def _save_and_build_response(
    db: Session,
    transcript: str,
    extracted: dict,
    latitude: float,
    longitude: float,
    preferred_language: str,
) -> BystanderReportResponse:
    """Persist structured emergency data and attach validated first-aid steps."""
    emergency = Emergency(
        emergency_type=extracted["emergency_type"],
        patient_condition=extracted["patient_condition"],
        injury_details=extracted["injury_details"],
        latitude=latitude,
        longitude=longitude,
        severity=extracted["severity"],
        status="reported",
    )
    try:
        db.add(emergency)
        db.commit()
        db.refresh(emergency)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save emergency report.",
        ) from exc

    first_aid = get_first_aid_guidance(
        emergency_type=emergency.emergency_type,
        patient_condition=emergency.patient_condition,
        injury_details=emergency.injury_details,
        language=preferred_language,
    )

    return BystanderReportResponse(
        emergency=emergency,
        transcript=transcript,
        detected_language=extracted.get("detected_language", preferred_language),
        first_aid=FirstAidGuidance(**first_aid),
    )


@router.post(
    "/report-text",
    response_model=BystanderReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report emergency via text (with Gemini extraction + validated first aid)",
)
def report_emergency_text(
    payload: BystanderTextReportRequest,
    db: Session = Depends(get_db),
) -> BystanderReportResponse:
    """Structure a text emergency report using Gemini and return validated first aid."""
    try:
        extracted = extract_emergency_details(
            transcript=payload.text,
            language_hint=payload.language,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI extraction failed: {exc}",
        ) from exc

    return _save_and_build_response(
        db=db,
        transcript=payload.text,
        extracted=extracted,
        latitude=payload.latitude,
        longitude=payload.longitude,
        preferred_language=payload.language,
    )


@router.post(
    "/report-voice",
    response_model=BystanderReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report emergency via voice (Whisper + Gemini + validated first aid)",
)
async def report_emergency_voice(
    audio: UploadFile = File(...),
    latitude: float = Form(..., ge=-90.0, le=90.0),
    longitude: float = Form(..., ge=-180.0, le=180.0),
    language: SupportedLanguage = Form("en"),
    db: Session = Depends(get_db),
) -> BystanderReportResponse:
    """Transcribe voice with Whisper, structure with Gemini, save, and return first aid."""
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )

    try:
        transcript = transcribe_audio(
            audio_bytes=audio_bytes,
            filename=audio.filename or "report.m4a",
            language=language,
        )
        extracted = extract_emergency_details(
            transcript=transcript,
            language_hint=language,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Voice processing failed: {exc}",
        ) from exc

    return _save_and_build_response(
        db=db,
        transcript=transcript,
        extracted=extracted,
        latitude=latitude,
        longitude=longitude,
        preferred_language=language,
    )


@router.get(
    "/first-aid",
    response_model=FirstAidGuidance,
    summary="Get validated first-aid instructions",
)
def fetch_first_aid(
    emergency_type: str = Query(..., min_length=1),
    condition: str = Query(default=""),
    language: SupportedLanguage = Query(default="en"),
) -> FirstAidGuidance:
    """Retrieve validated first-aid instructions in the requested language."""
    guidance = get_first_aid_guidance(
        emergency_type=emergency_type,
        patient_condition=condition,
        language=language,
    )
    return FirstAidGuidance(**guidance)


@router.post(
    "/tts",
    summary="Synthesize regional-language first-aid audio (Tamil, Telugu, Hindi, English)",
)
def text_to_speech(payload: TtsRequest) -> Response:
    """Return WAV audio for first-aid instructions in the requested language."""
    try:
        audio_bytes = synthesize_speech(text=payload.text, language=payload.language)
        return Response(content=audio_bytes, media_type="audio/wav")
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"TTS generation failed: {exc}",
        ) from exc


@router.post(
    "/auto-sos",
    status_code=status.HTTP_201_CREATED,
    summary="Trigger automated crash/fall SOS and prepare family SMS alert",
)
def trigger_auto_sos(
    payload: AutoSosRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Persist an automated Non-Bystander crash/fall emergency for Dispatcher."""
    contacts_summary = ", ".join(f"{c.name} ({c.phone})" for c in payload.family_contacts)
    condition = (
        f"Automated crash/fall detected ({payload.trigger_source}, "
        f"{payload.peak_g_force:.1f}g / {payload.peak_rotation_rad_s:.1f} rad/s) — "
        "user did not cancel within 3s."
    )
    injury_details = (
        f"Family SMS alert: UNVERIFIED (pending user confirmation for {contacts_summary})"
        if contacts_summary
        else "Solo driver / home user (no emergency contacts stored)"
    )

    emergency = Emergency(
        emergency_type="auto_crash_or_fall",
        patient_condition=condition,
        injury_details=injury_details,
        latitude=payload.latitude,
        longitude=payload.longitude,
        severity="critical",
        status="reported",
    )
    try:
        db.add(emergency)
        db.commit()
        db.refresh(emergency)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save automated SOS emergency.",
        ) from exc

    maps_link = f"https://maps.google.com/?q={payload.latitude},{payload.longitude}"
    sms_message = (
        f"GOLDENHOUR AI TEST EMERGENCY ALERT (#{emergency.emergency_id}): "
        f"Possible crash/fall detected with no response in 3s. "
        f"Location: {payload.latitude:.5f}, {payload.longitude:.5f} ({maps_link}). "
        f"NOTE: Verify safety and call 108 / 112 if needed."
    )

    return {
        "emergency": EmergencyResponse.model_validate(emergency).model_dump(),
        "sms_message": sms_message,
        "delivery_status": "unverified",
        "pending_contacts": [c.model_dump() for c in payload.family_contacts],
        "notice": "SMS app launch is NOT delivery confirmation. Never mark family notified until verified.",
    }
