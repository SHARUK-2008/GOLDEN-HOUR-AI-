from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SeverityLevel = Literal["low", "medium", "high", "critical"]
EmergencyStatus = Literal[
    "reported",
    "dispatched",
    "en_route",
    "on_scene",
    "transporting",
    "arrived",
    "resolved",
    "cancelled",
]


class EmergencyCreate(BaseModel):
    """Request payload for reporting a new emergency."""

    emergency_type: str = Field(..., min_length=1, max_length=100, examples=["road_accident"])
    patient_condition: str = Field(..., min_length=1, examples=["conscious but bleeding"])
    injury_details: str | None = Field(default=None, examples=["left leg laceration"])
    latitude: float = Field(..., ge=-90.0, le=90.0, examples=[13.0827])
    longitude: float = Field(..., ge=-180.0, le=180.0, examples=[80.2707])
    severity: SeverityLevel = Field(..., examples=["high"])

    @field_validator("emergency_type", "patient_condition")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank or whitespace only.")
        return cleaned

    @field_validator("injury_details")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class EmergencyStatusUpdate(BaseModel):
    """Request payload for updating an emergency's status."""

    status: EmergencyStatus = Field(..., examples=["dispatched"])


class EmergencyResponse(BaseModel):
    """Standard response representation of an emergency record."""

    emergency_id: int
    emergency_type: str
    patient_condition: str
    injury_details: str | None
    latitude: float
    longitude: float
    severity: str
    status: str
    assigned_hospital_id: str | None = None
    assigned_hospital_name: str | None = None
    assigned_ambulance_id: str | None = None
    assigned_eta_minutes: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


SupportedLanguage = Literal["en", "ta", "te", "hi"]


class BystanderTextReportRequest(BaseModel):
    """Request payload for a bystander text emergency report."""

    text: str = Field(..., min_length=1, examples=["Road accident near Anna Nagar, person bleeding from left leg"])
    language: SupportedLanguage = Field(default="en", examples=["en"])
    latitude: float = Field(..., ge=-90.0, le=90.0, examples=[13.0827])
    longitude: float = Field(..., ge=-180.0, le=180.0, examples=[80.2707])

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Report text cannot be blank.")
        return cleaned


class FirstAidGuidance(BaseModel):
    """Validated first-aid instructions from the curated knowledge base."""

    category: str
    title: str
    language: str
    steps: list[str]
    warnings: list[str]
    source: str


class TtsRequest(BaseModel):
    """Request payload for regional-language text-to-speech synthesis."""

    text: str = Field(..., min_length=1)
    language: SupportedLanguage = Field(default="en")


class DispatchConfirmRequest(BaseModel):
    """Dispatcher approval payload assigning a hospital and ambulance."""

    hospital_id: str = Field(..., min_length=1, examples=["HOSP-CHN-01"])
    ambulance_id: str = Field(..., min_length=1, examples=["AMB-TN01-108"])


class AmbulanceLoginRequest(BaseModel):
    """Driver login/registration payload with ambulance name, van ID, and GPS."""

    ambulance_name: str = Field(..., min_length=1, max_length=120, examples=["GoldenHour Rescue 1"])
    van_id: str = Field(..., min_length=1, max_length=64, examples=["TN-01-AMB-777"])
    latitude: float = Field(..., ge=-90.0, le=90.0, examples=[12.9718])
    longitude: float = Field(..., ge=-180.0, le=180.0, examples=[80.0431])
    unit_type: str = Field(default="ALS (Registered Unit)", max_length=80)

    @field_validator("ambulance_name", "van_id")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class HospitalLoginRequest(BaseModel):
    """Hospital registration/login payload with name, location, and capacity."""

    hospital_id: str | None = Field(default=None, max_length=64)
    name: str = Field(..., min_length=1, max_length=200, examples=["Saveetha Emergency Center"])
    area: str = Field(default="Chennai", max_length=200)
    latitude: float = Field(..., ge=-90.0, le=90.0, examples=[12.9718])
    longitude: float = Field(..., ge=-180.0, le=180.0, examples=[80.0431])
    er_available: bool = True
    icu_beds_available: int = Field(default=6, ge=0, le=500)
    general_beds_available: int = Field(default=20, ge=0, le=2000)
    doctors_on_duty: int = Field(default=8, ge=0, le=200)
    specialties: list[str] = Field(default_factory=lambda: ["trauma", "cardiac", "general_emergency"])
    equipment: list[str] = Field(default_factory=lambda: ["Ventilator", "Defibrillator", "CT Scan", "Blood Bank"])
    specialists_on_duty: list[str] = Field(default_factory=lambda: ["Trauma Surgeon", "Cardiologist"])
    phone: str = Field(default="+91-44-0000-0108", max_length=64)


class HospitalResourcesUpdate(BaseModel):
    """Payload for hospital staff to update live bed/ER/doctor availability."""

    er_available: bool | None = None
    icu_beds_available: int | None = Field(default=None, ge=0, le=500)
    general_beds_available: int | None = Field(default=None, ge=0, le=2000)
    doctors_on_duty: int | None = Field(default=None, ge=0, le=200)


class FamilyContact(BaseModel):
    """Stored family contact for automated Non-Bystander SMS alerts."""

    name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=5, max_length=32)


class AutoSosRequest(BaseModel):
    """Automated crash/fall SOS triggered after 3-second cancel window expires."""

    trigger_source: str = Field(default="accelerometer_gyroscope_impact", max_length=100)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    peak_g_force: float = Field(default=3.2, ge=0.0)
    peak_rotation_rad_s: float = Field(default=4.0, ge=0.0)
    family_contacts: list[FamilyContact] = Field(default_factory=list)


class BystanderReportResponse(BaseModel):
    """Combined response containing the saved emergency and first-aid guidance."""

    emergency: EmergencyResponse
    transcript: str
    detected_language: str
    first_aid: FirstAidGuidance
