import uuid

from pydantic import BaseModel, EmailStr, Field


class RegisterSocietyLeadRequest(BaseModel):
    organization_name: str = Field(
        ..., json_schema_extra={"example": "Green Valley Society"}
    )
    primary_contact_name: str = Field(
        ..., json_schema_extra={"example": "Mahavir Rajpurohit"}
    )
    email: EmailStr = Field(..., json_schema_extra={"example": "mahavir@example.com"})
    mobile: str = Field(..., json_schema_extra={"example": "+919876543210"})
    city: str = Field(..., json_schema_extra={"example": "Mumbai"})
    expected_flats: int | None = Field(default=100, json_schema_extra={"example": 150})
    expected_admins: int | None = Field(default=3, json_schema_extra={"example": 3})
    comments: str | None = None


class UpdateSocietyLeadStatusRequest(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "in_discussion"})
    comments: str | None = None


class PlatformCreateSocietyRequest(BaseModel):
    name: str = Field(..., json_schema_extra={"example": "Green Valley Residency"})
    registration_no: str = Field(
        ..., json_schema_extra={"example": "RWA/MUM/2026/8921"}
    )
    address: str = Field(
        ..., json_schema_extra={"example": "123 Palm Avenue, Bandra West"}
    )
    city: str = Field(..., json_schema_extra={"example": "Mumbai"})
    state: str = Field(..., json_schema_extra={"example": "Maharashtra"})
    country: str = Field(default="India", json_schema_extra={"example": "India"})
    zipcode: str = Field(..., json_schema_extra={"example": "400050"})
    email: EmailStr | None = None
    phone: str | None = None
    status: str | None = "active"


class PlatformCreateSocietyFromLeadRequest(BaseModel):
    plan: str | None = Field(default="GOLD", json_schema_extra={"example": "GOLD"})
    valid_months: int | None = Field(default=12, json_schema_extra={"example": 12})
    registration_no: str | None = Field(
        default=None, json_schema_extra={"example": "RWA/MUM/2026/8921"}
    )
    address: str | None = Field(
        default=None, json_schema_extra={"example": "123 Palm Avenue, Bandra West"}
    )
    state: str | None = Field(
        default="Maharashtra", json_schema_extra={"example": "Maharashtra"}
    )
    zipcode: str | None = Field(
        default="000000", json_schema_extra={"example": "400050"}
    )


class PlatformCreateSubscriptionRequest(BaseModel):
    society_id: uuid.UUID
    plan: str = Field(default="GOLD", json_schema_extra={"example": "GOLD"})
    valid_months: int = Field(default=12, json_schema_extra={"example": 12})
    max_admins: int = Field(default=5, json_schema_extra={"example": 5})
    max_storage_gb: int = Field(default=10, json_schema_extra={"example": 10})


class PlatformCreateAdminRequest(BaseModel):
    society_id: uuid.UUID
    first_name: str = Field(..., json_schema_extra={"example": "John"})
    last_name: str = Field(..., json_schema_extra={"example": "Doe"})
    email: EmailStr = Field(..., json_schema_extra={"example": "admin@greenvalley.com"})
    mobile: str = Field(..., json_schema_extra={"example": "+919876543210"})
