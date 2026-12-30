"""AI services for Whisper speech-to-text and Gemini emergency extraction."""

import base64
import io
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from dotenv import load_dotenv
from google import genai
from openai import OpenAI

load_dotenv(override=True)

ALLOWED_SEVERITIES = {"low", "medium", "high", "critical"}


def _guess_audio_mime(filename: str) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".wav"):
        return "audio/wav"
    if lower.endswith(".mp3"):
        return "audio/mp3"
    if lower.endswith(".ogg"):
        return "audio/ogg"
    if lower.endswith(".webm"):
        return "audio/webm"
    return "audio/mp4"


def _transcribe_with_gemini(
    audio_bytes: bytes,
    filename: str = "report.m4a",
    language: str | None = None,
) -> str:
    """Transcribe regional-language emergency audio using Gemini."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        raise RuntimeError("Neither OpenAI Whisper nor GEMINI_API_KEY is available.")

    client = genai.Client(api_key=gemini_key, http_options={"timeout": 20_000})
    mime_type = _guess_audio_mime(filename)
    audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    lang_note = f" (spoken in {language})" if language else ""

    interaction = client.interactions.create(
        model="gemini-3.5-flash-lite",
        input=[
            {"type": "audio", "mime_type": mime_type, "data": audio_b64},
            {
                "type": "text",
                "text": (
                    f"Transcribe this emergency voice report{lang_note} verbatim. "
                    "Return ONLY the spoken words, with no extra commentary."
                ),
            },
        ],
        store=False,
    )
    cleaned = (interaction.output_text or "").strip()
    if not cleaned:
        raise ValueError("Gemini returned an empty transcription.")
    return cleaned


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "report.m4a",
    language: str | None = None,
) -> str:
    """Transcribe emergency audio via OpenAI Whisper, falling back to Gemini."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key:
        try:
            client = OpenAI(api_key=api_key, timeout=10.0)
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = filename or "report.m4a"

            kwargs: dict[str, Any] = {
                "model": "whisper-1",
                "file": audio_file,
            }
            if language and language.strip().lower() in {"en", "ta", "te", "hi"}:
                kwargs["language"] = language.strip().lower()

            transcription = client.audio.transcriptions.create(**kwargs)
            text = (getattr(transcription, "text", "") or "").strip()
            if text:
                return text
        except Exception:
            pass

    return _transcribe_with_gemini(audio_bytes, filename=filename, language=language)


def _strip_json_fences(raw_text: str) -> str:
    """Remove optional Markdown code fences around JSON output."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _fallback_extract(transcript: str, language_hint: str) -> dict[str, Any]:
    """Fast deterministic extraction if Gemini API is slow or unavailable."""
    lower = transcript.lower()
    if any(k in lower for k in ("cardiac", "heart", "chest pain", "unconscious", "collapse")):
        emergency_type = "cardiac_arrest"
        severity = "critical"
    elif any(k in lower for k in ("burn", "fire", "scald", "shock")):
        emergency_type = "burns"
        severity = "high"
    elif any(k in lower for k in ("choke", "choking", "breathing", "asthma", "suffocating")):
        emergency_type = "choking"
        severity = "critical"
    elif any(k in lower for k in ("fracture", "broken", "bone", "spine", "neck")):
        emergency_type = "fracture"
        severity = "high"
    elif any(k in lower for k in ("accident", "crash", "bleed", "blood", "wound", "cut")):
        emergency_type = "road_accident"
        severity = "high"
    else:
        emergency_type = "medical_emergency"
        severity = "medium"

    return {
        "emergency_type": emergency_type,
        "patient_condition": transcript,
        "injury_details": transcript if any(k in lower for k in ("bleed", "burn", "fracture", "cut", "leg", "arm", "head")) else None,
        "severity": severity,
        "detected_language": language_hint or "en",
    }


def extract_emergency_details(
    transcript: str,
    language_hint: str = "en",
) -> dict[str, Any]:
    """Use Gemini API to structure an unstructured regional-language emergency report."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

    client = genai.Client(api_key=api_key, http_options={"timeout": 8_000})
    prompt = f"""You are an emergency triage extraction assistant for GoldenHour AI.
Convert the following bystander emergency report (which may be in Tamil, Telugu, Hindi, English, or code-mixed) into a strict JSON object.
Do not invent facts not present in the report, and do not give medical advice.

Bystander report (language hint: {language_hint}):
\"\"\"{transcript}\"\"\"

Return ONLY valid JSON with these exact keys:
- "emergency_type": short snake_case category (e.g., "road_accident", "cardiac_arrest", "burns", "bleeding", "choking", "fracture", "medical_emergency")
- "patient_condition": concise English description of the patient's state
- "injury_details": concise English description of visible injuries, or null if none mentioned
- "severity": one of "low", "medium", "high", "critical"
- "detected_language": ISO 639-1 code ("en", "ta", "te", "hi", or best match)
"""

    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(
            client.interactions.create,
            model="gemini-3.5-flash-lite",
            input=prompt,
            store=False,
        )
        interaction = future.result(timeout=6.0)
        raw_output = interaction.output_text or ""
        parsed = json.loads(_strip_json_fences(raw_output))
    except Exception:
        return _fallback_extract(transcript, language_hint)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    severity = str(parsed.get("severity", "high")).strip().lower()
    if severity not in ALLOWED_SEVERITIES:
        severity = "high"

    emergency_type = str(parsed.get("emergency_type", "medical_emergency")).strip() or "medical_emergency"
    patient_condition = str(parsed.get("patient_condition", transcript)).strip() or transcript
    injury_details = parsed.get("injury_details")
    if injury_details is not None:
        injury_details = str(injury_details).strip() or None
    detected_language = str(parsed.get("detected_language", language_hint)).strip().lower() or "en"

    return {
        "emergency_type": emergency_type[:100],
        "patient_condition": patient_condition,
        "injury_details": injury_details,
        "severity": severity,
        "detected_language": detected_language,
    }


def _fallback_editable_fields(transcript: str, language_hint: str) -> dict[str, Any]:
    """Deterministic editable-field extraction if Gemini is slow, offline, or unconfigured."""
    text = (transcript or "").strip()
    lower = text.lower()

    incident_type = "unclassified"
    if any(k in lower for k in ("crash", "accident", "bike", "car", "bus", "collision", "road")):
        incident_type = "road_accident"
    elif any(k in lower for k in ("cardiac", "heart", "chest pain", "unconscious", "not breathing")):
        incident_type = "cardiac_or_breathing"
    elif any(k in lower for k in ("burn", "fire", "scald")):
        incident_type = "burns"
    elif any(k in lower for k in ("chok", "airway")):
        incident_type = "choking"

    location = None
    loc_match = re.search(r"(?:near|at|opposite|beside|daggara|paas)\s+([a-z0-9 ,\-]{3,45})", lower)
    if loc_match:
        location = loc_match.group(1).strip(" .,")
    elif any(k in lower for k in ("punjagutta", "flyover", "begumpet", "mehdipatnam", "ameerpet", "koti")):
        location = text[:45]

    victim_count = None
    vc_match = re.search(r"\b(\d{1,2})\s*(?:people|persons|injured|victims|members|mandi|log)\b", lower)
    if vc_match:
        victim_count = int(vc_match.group(1))
    elif any(k in lower for k in ("two ", "iddaru", "do log", "रेंడు")):
        victim_count = 2
    elif any(k in lower for k in ("one ", "single", "okaru", "ek ")):
        victim_count = 1

    symptoms = []
    for key, label in (
        ("unconscious", "unconscious"), ("behosh", "unconscious"), ("spruha ledu", "unconscious"),
        ("not breathing", "not breathing"), ("no breath", "not breathing"), ("saans nahi", "not breathing"), ("swasa ledu", "not breathing"),
        ("bleed", "bleeding"), ("blood", "bleeding"), ("raktham", "bleeding"), ("khoon", "bleeding"),
        ("burn", "burn"), ("chest pain", "chest pain"), ("fracture", "suspected fracture"),
    ):
        if key in lower and label not in symptoms:
            symptoms.append(label)

    uncertain: list[str] = []
    if not location:
        uncertain.append("location")
    if incident_type == "unclassified":
        uncertain.append("incident_type")
    if victim_count is None:
        uncertain.append("victim_count")
    if not symptoms:
        uncertain.append("symptoms")
    if any(w in lower for w in ("maybe", "unsure", "unknown", "not sure", "other side")):
        uncertain.append("location")

    return {
        "location": location,
        "incident_type": incident_type,
        "victim_count": victim_count,
        "symptoms": ", ".join(symptoms) if symptoms else None,
        "detected_language": language_hint or "en",
        "uncertain_fields": sorted(set(uncertain)),
        "extraction_source": "deterministic_fallback",
        "notice": "No diagnosis or medical advice generated. Verify uncertain fields manually.",
    }


def extract_editable_fields(transcript: str, language_hint: str = "en") -> dict[str, Any]:
    """Turn Telugu-English, Hindi, Tamil, or English text into editable intake fields.

    Uses Gemini when configured (6s hard cap) and cleanly falls back to
    deterministic extraction on timeout, missing key, or network error.
    Never outputs diagnoses or invented first-aid instructions.
    """
    text = (transcript or "").strip()
    if not text:
        return _fallback_editable_fields("", language_hint)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _fallback_editable_fields(text, language_hint)

    client = genai.Client(api_key=api_key, http_options={"timeout": 8_000})
    prompt = f"""Extract structured emergency intake facts ONLY from this text (may be Telugu-English, Hindi, Tamil, or English).
Rules:
- Do NOT diagnose any condition.
- Do NOT invent first-aid advice or facts not stated.
- Use null for any missing or unclear value and list its key inside "uncertain_fields".

Text (hint: {language_hint}):
\"\"\"{text}\"\"\"

Return ONLY valid JSON with keys:
- "location": string or null
- "incident_type": short label (e.g. "road_accident", "cardiac_or_breathing", "burns", "choking", "unclassified")
- "victim_count": integer or null
- "symptoms": comma-separated observed words or null
- "detected_language": "te", "hi", "ta", "en", or "code_mixed"
- "uncertain_fields": array of keys from ["location","incident_type","victim_count","symptoms"] that are unclear or missing
"""
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(
            client.interactions.create,
            model="gemini-3.5-flash-lite",
            input=prompt,
            store=False,
        )
        interaction = future.result(timeout=6.0)
        parsed = json.loads(_strip_json_fences(interaction.output_text or ""))
        if not isinstance(parsed, dict):
            return _fallback_editable_fields(text, language_hint)
        vc = parsed.get("victim_count")
        vc_int = int(vc) if isinstance(vc, (int, float)) and 1 <= int(vc) <= 50 else None
        uncertain = [
            str(x) for x in (parsed.get("uncertain_fields") or [])
            if x in {"location", "incident_type", "victim_count", "symptoms"}
        ]
        if not parsed.get("location") and "location" not in uncertain:
            uncertain.append("location")
        if vc_int is None and "victim_count" not in uncertain:
            uncertain.append("victim_count")
        return {
            "location": str(parsed["location"]).strip() if parsed.get("location") else None,
            "incident_type": str(parsed.get("incident_type") or "unclassified").strip()[:80],
            "victim_count": vc_int,
            "symptoms": str(parsed["symptoms"]).strip() if parsed.get("symptoms") else None,
            "detected_language": str(parsed.get("detected_language") or language_hint).strip()[:16],
            "uncertain_fields": sorted(set(uncertain)),
            "extraction_source": "gemini_live",
            "notice": "Review and edit extracted fields. No diagnosis or invented first-aid advice.",
        }
    except Exception:
        return _fallback_editable_fields(text, language_hint)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def synthesize_speech(text: str, language: str = "en") -> bytes:
    """Generate natural regional-language speech (WAV) using Gemini TTS."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

    lang_names = {
        "en": "English",
        "ta": "Tamil",
        "te": "Telugu",
        "hi": "Hindi",
    }
    lang_label = lang_names.get(language.lower(), "English")
    client = genai.Client(
        api_key=api_key,
        http_options={"api_version": "v1beta", "timeout": 25_000},
    )

    interaction = client.interactions.create(
        model="gemini-3.8-flash-tts",
        input=f"Read the following medical first-aid instructions clearly and calmly in {lang_label}:\n\n{text}",
        response_modalities=["audio"],
        store=False,
    )
    if not interaction.output_audio or not interaction.output_audio.data:
        raise RuntimeError("Gemini TTS returned no audio data.")
    return base64.b64decode(interaction.output_audio.data)
