from datetime import datetime
from pydantic import BaseModel, Field, model_validator
from typing import Any


class AssetCreate(BaseModel):
    asset_id: str = Field(..., max_length=100, description="Unique asset identifier e.g. MACHINE-001")
    name: str = Field(..., max_length=255)
    description: str | None = None
    location: str | None = Field(None, max_length=255)
    plc_ip_address: str | None = Field(None, max_length=45)
    plc_rack: int | None = None
    plc_slot: int | None = None


class AssetUpdate(BaseModel):
    name: str | None = Field(None, max_length=255)
    description: str | None = None
    location: str | None = Field(None, max_length=255)
    plc_ip_address: str | None = Field(None, max_length=45)
    plc_rack: int | None = None
    plc_slot: int | None = None
    is_active: bool | None = None


class AssetOut(BaseModel):
    id: int
    asset_id: str = ""
    name: str
    description: str | None
    location: str | None
    plc_ip_address: str | None
    plc_rack: int | None
    plc_slot: int | None
    qr_code_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def map_emaint_id(cls, data: Any) -> Any:
        # When constructing from ORM object, map emaint_asset_id → asset_id
        if hasattr(data, "emaint_asset_id"):
            return {
                "id": data.id,
                "asset_id": data.emaint_asset_id,
                "name": data.name,
                "description": data.description,
                "location": data.location,
                "plc_ip_address": data.plc_ip_address,
                "plc_rack": data.plc_rack,
                "plc_slot": data.plc_slot,
                "qr_code_url": data.qr_code_url,
                "is_active": data.is_active,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data
