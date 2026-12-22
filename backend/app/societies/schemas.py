import uuid
from datetime import datetime

from app.societies.models import (
    ResidencyType,
    ResidentStatus,
    SocietyRole,
    SocietyStatus,
    UnitStatus,
    UnitType,
    VehicleType,
)
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- User & Base Config ---
class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Membership Schemas ---
class RequestMembershipPayload(BaseModel):
    society_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    role: str | None = Field(
        default="resident", json_schema_extra={"example": "resident"}
    )

    @field_validator("unit_id", mode="before")
    @classmethod
    def empty_unit_id_to_none(cls, v):
        if v == "" or v is None:
            return None
        return v


class RejectMembershipPayload(BaseModel):
    reason: str | None = None


# --- Society Schemas ---
class SocietyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    registration_no: str = Field(..., min_length=2, max_length=50)
    address: str = Field(..., min_length=5, max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    country: str = Field(..., min_length=2, max_length=100)
    zipcode: str = Field(..., min_length=3, max_length=20)
    email: EmailStr | None = None
    phone: str | None = None


class SocietyUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    zipcode: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    status: SocietyStatus | None = None


class SocietyResponse(BaseSchema):
    id: uuid.UUID
    name: str
    registration_no: str
    address: str
    city: str
    state: str
    country: str
    zipcode: str
    email: str | None
    phone: str | None
    status: str
    created_at: datetime
    updated_at: datetime


# --- Building Schemas ---
class BuildingCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class BuildingUpdate(BaseModel):
    name: str | None = None


class BuildingResponse(BaseSchema):
    id: uuid.UUID
    society_id: uuid.UUID
    name: str
    created_at: datetime


# --- Floor Schemas ---
class FloorCreate(BaseModel):
    floor_number: int
    floor_name: str | None = None


class FloorUpdate(BaseModel):
    floor_number: int | None = None
    floor_name: str | None = None


class FloorResponse(BaseSchema):
    id: uuid.UUID
    building_id: uuid.UUID
    floor_number: int
    floor_name: str | None
    created_at: datetime


# --- Unit Schemas ---
class UnitCreate(BaseModel):
    unit_number: str = Field(..., min_length=1, max_length=20)
    unit_type: UnitType = UnitType.FLAT
    status: UnitStatus = UnitStatus.VACANT


class UnitUpdate(BaseModel):
    unit_number: str | None = None
    unit_type: UnitType | None = None
    status: UnitStatus | None = None


class UnitResponse(BaseSchema):
    id: uuid.UUID
    floor_id: uuid.UUID
    unit_number: str
    unit_type: str
    status: str
    created_at: datetime


# --- Resident Schemas ---
class ResidentAssign(BaseModel):
    user_id: uuid.UUID
    residency_type: ResidencyType = ResidencyType.TENANT
    is_primary_contact: bool = False
    start_date: datetime | None = None
    end_date: datetime | None = None


class ResidentUpdate(BaseModel):
    residency_type: ResidencyType | None = None
    is_primary_contact: bool | None = None
    status: ResidentStatus | None = None
    end_date: datetime | None = None


class ResidentResponse(BaseSchema):
    id: uuid.UUID
    unit_id: uuid.UUID
    user_id: uuid.UUID
    residency_type: str
    is_primary_contact: bool
    start_date: datetime | None
    end_date: datetime | None
    status: str
    created_at: datetime


# --- Vehicle Schemas ---
class VehicleRegister(BaseModel):
    resident_id: uuid.UUID | None = None
    vehicle_type: VehicleType = VehicleType.CAR
    registration_number: str = Field(..., min_length=3, max_length=30)


class VehicleResponse(BaseSchema):
    id: uuid.UUID
    unit_id: uuid.UUID
    resident_id: uuid.UUID | None
    vehicle_type: str
    registration_number: str
    created_at: datetime


# --- Scoped Role Schemas ---
class UserSocietyRoleAssign(BaseModel):
    user_id: uuid.UUID
    role: SocietyRole = SocietyRole.MEMBER


class UserSocietyRoleResponse(BaseSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    society_id: uuid.UUID
    role: str
    created_at: datetime


class FloorProvisionOverride(BaseModel):
    floor_number: int = Field(..., ge=0, le=150)
    floor_name: str | None = None
    units_count: int = Field(..., ge=0, le=50)
    unit_prefix: str | None = None


# --- Bulk Provisioning Schemas ---
class BuildingProvision(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    number_of_floors: int = Field(..., ge=1, le=150)
    units_per_floor: int = Field(..., ge=1, le=50)
    custom_floors: list[FloorProvisionOverride] | None = None


class BulkProvisionRequest(BaseModel):
    buildings: list[BuildingProvision]


class BuildingPopulateRequest(BaseModel):
    number_of_floors: int = Field(..., ge=1, le=150)
    units_per_floor: int = Field(..., ge=1, le=50)
    custom_floors: list[FloorProvisionOverride] | None = None
