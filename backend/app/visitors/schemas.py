import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.visitors.models import (
    VisitorType,
)

# --- Pass DTOs ---


class VisitorPassCreate(BaseModel):
    unit_id: uuid.UUID | None = None
    visitor_name: str = Field(
        ..., min_length=1, max_length=100, json_schema_extra={"example": "Aarav Sharma"}
    )
    visitor_phone: str = Field(
        ..., min_length=7, max_length=20, json_schema_extra={"example": "+919876543210"}
    )
    visitor_type: str = Field(
        default=VisitorType.GUEST.value, json_schema_extra={"example": "guest"}
    )
    valid_hours: int | None = Field(
        default=12, ge=1, le=168, json_schema_extra={"example": 12}
    )
    valid_from: datetime | None = None
    vehicle_number: str | None = Field(
        default=None, json_schema_extra={"example": "MH01AB1234"}
    )
    expected_delivery_company: str | None = Field(
        default=None, json_schema_extra={"example": "Amazon"}
    )
    notes: str | None = None


class VisitorPassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    society_id: uuid.UUID
    unit_id: uuid.UUID
    created_by_user_id: uuid.UUID
    visitor_name: str
    visitor_phone: str
    visitor_type: str
    passcode: str
    qr_code_token: str
    valid_from: datetime
    valid_until: datetime
    status: str
    vehicle_number: str | None = None
    expected_delivery_company: str | None = None
    notes: str | None = None
    created_at: datetime


# --- Gatekeeper Verification & Check-In DTOs ---


class PasscodeCheckInRequest(BaseModel):
    passcode: str = Field(
        ..., min_length=6, max_length=6, json_schema_extra={"example": "849201"}
    )
    gate_number: str | None = Field(
        default=None, json_schema_extra={"example": "Gate 1 - Main"}
    )


class QRCheckInRequest(BaseModel):
    qr_token: str = Field(
        ..., min_length=16, json_schema_extra={"example": "abc123token..."}
    )
    gate_number: str | None = Field(
        default=None, json_schema_extra={"example": "Gate 1 - Main"}
    )


class QuickCheckInRequest(BaseModel):
    unit_id: uuid.UUID
    visitor_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        json_schema_extra={"example": "Ramesh Delivery"},
    )
    visitor_phone: str = Field(
        ..., min_length=7, max_length=20, json_schema_extra={"example": "+919123456780"}
    )
    visitor_type: str = Field(
        default=VisitorType.DELIVERY.value, json_schema_extra={"example": "delivery"}
    )
    company_name: str | None = Field(
        default=None, json_schema_extra={"example": "Swiggy"}
    )
    vehicle_number: str | None = Field(
        default=None, json_schema_extra={"example": "MH02CD5678"}
    )
    gate_number: str | None = Field(
        default="Gate 1", json_schema_extra={"example": "Gate 1 - North"}
    )


class CheckOutRequest(BaseModel):
    gate_number: str | None = Field(
        default=None, json_schema_extra={"example": "Gate 1 - Main"}
    )


class VisitorLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    society_id: uuid.UUID
    unit_id: uuid.UUID
    pass_id: uuid.UUID | None = None
    visitor_name: str
    visitor_phone: str
    visitor_type: str
    entry_type: str
    status: str
    vehicle_number: str | None = None
    company_name: str | None = None
    gate_number: str | None = None
    check_in_time: datetime
    check_out_time: datetime | None = None
    checked_in_by: uuid.UUID | None = None
    checked_out_by: uuid.UUID | None = None
    rejection_reason: str | None = None
    created_at: datetime


# --- Metrics & Overstay Summary DTOs ---


class ActiveVisitorsSummary(BaseModel):
    total_inside: int
    deliveries_inside: int
    cabs_inside: int
    guests_inside: int
    services_inside: int
    overstay_count: int
