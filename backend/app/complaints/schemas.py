import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.complaints.models import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintScope,
)


class ComplaintCreate(BaseModel):
    unit_id: uuid.UUID | None = Field(
        default=None, json_schema_extra={"example": "a1b2c3d4-..."}
    )
    title: str = Field(
        ...,
        min_length=3,
        max_length=150,
        json_schema_extra={"example": "Water leakage in master bathroom"},
    )
    description: str = Field(
        ...,
        min_length=5,
        json_schema_extra={
            "example": "The faucet in the master bathroom is continuously leaking causing water accumulation."
        },
    )
    category: str = Field(
        default=ComplaintCategory.PLUMBING.value,
        json_schema_extra={"example": "plumbing"},
    )
    scope: str = Field(
        default=ComplaintScope.PERSONAL_UNIT.value,
        json_schema_extra={"example": "personal_unit"},
    )
    priority: str = Field(
        default=ComplaintPriority.P3_MEDIUM.value,
        json_schema_extra={"example": "p3_medium"},
    )
    common_area_location: str | None = Field(
        default=None, json_schema_extra={"example": "Tower B Ground Floor Lobby"}
    )
    photos: list[str] | None = Field(
        default=None,
        json_schema_extra={"example": ["https://s3.amazonaws.com/bucket/leak.jpg"]},
    )


class ComplaintAssignRequest(BaseModel):
    assigned_to_user_id: uuid.UUID | None = None
    assigned_vendor_name: str | None = Field(
        default=None,
        max_length=100,
        json_schema_extra={"example": "QuickFix Plumbing Services"},
    )
    assigned_vendor_phone: str | None = Field(
        default=None, max_length=20, json_schema_extra={"example": "+919876543210"}
    )
    notes: str | None = None


class ComplaintStatusUpdateRequest(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "in_progress"})
    notes: str | None = None


class ComplaintResolveRequest(BaseModel):
    resolution_notes: str = Field(
        ...,
        min_length=3,
        json_schema_extra={
            "example": "Replaced the damaged washer valve in the master faucet. Leakage resolved."
        },
    )
    resolution_photos: list[str] | None = None


class ComplaintCloseRequest(BaseModel):
    resident_rating: int = Field(..., ge=1, le=5, json_schema_extra={"example": 5})
    resident_feedback: str | None = Field(
        default=None,
        json_schema_extra={
            "example": "Very prompt service by the plumber. Highly satisfied!"
        },
    )


class ComplaintCommentCreate(BaseModel):
    comment: str = Field(
        ...,
        min_length=1,
        json_schema_extra={
            "example": "The technician visited at 4 PM and inspected the valve."
        },
    )
    is_internal: bool = Field(default=False, json_schema_extra={"example": False})
    attachment_url: str | None = None


class ComplaintCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    user_id: uuid.UUID
    comment: str
    is_internal: bool
    attachment_url: str | None = None
    created_at: datetime


class ComplaintTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    society_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID
    ticket_number: str
    title: str
    description: str
    category: str
    scope: str
    priority: str
    status: str
    common_area_location: str | None = None
    photos: list[str] | None = None
    sla_deadline: datetime
    is_overdue: bool = False
    assigned_to_user_id: uuid.UUID | None = None
    assigned_vendor_name: str | None = None
    assigned_vendor_phone: str | None = None
    assigned_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    resolution_notes: str | None = None
    resolution_photos: list[str] | None = None
    resident_rating: int | None = None
    resident_feedback: str | None = None
    created_at: datetime
    updated_at: datetime
    comments_count: int = 0
    creator_name: str | None = None
    creator_email: str | None = None
    creator_phone: str | None = None
    unit_number: str | None = None
    building_name: str | None = None
    floor_number: int | None = None


class ComplaintSummaryMetrics(BaseModel):
    total_tickets: int
    open_tickets: int
    assigned_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    closed_tickets: int
    overdue_sla_tickets: int
    average_rating: float | None = None
    average_satisfaction_rating: float | None = None
    by_category: dict[str, int]
