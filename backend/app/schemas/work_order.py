from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field, model_validator
from app.models.work_order import WOStatus


class WOCreate(BaseModel):
    wo_id: str = Field(..., max_length=100, description="Unique WO identifier e.g. WO-2026-001")
    asset_id: int
    description: str | None = None
    assigned_user_id: int | None = None


class WOUpdate(BaseModel):
    status: WOStatus | None = None
    description: str | None = None
    assigned_user_id: int | None = None


class SignOnPayload(BaseModel):
    signed_on_at: datetime | None = None  # defaults to now if omitted


class SignOffPayload(BaseModel):
    signed_off_at: datetime | None = None  # defaults to now if omitted
    corrective_action: str | None = None


class CorrectiveActionPayload(BaseModel):
    corrective_action: str = Field(..., min_length=1)


class WOOut(BaseModel):
    id: int
    wo_id: str = ""
    asset_id: int
    assigned_user_id: int | None
    status: WOStatus
    description: str | None
    corrective_action_raw: str | None
    corrective_action_refined: str | None
    sign_on_at: datetime | None
    sign_off_at: datetime | None
    downtime_minutes: int | None
    five_whys_triggered: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def map_emaint_id(cls, data: Any) -> Any:
        if hasattr(data, "emaint_wo_id"):
            return {
                "id": data.id,
                "wo_id": data.emaint_wo_id,
                "asset_id": data.asset_id,
                "assigned_user_id": data.assigned_user_id,
                "status": data.status,
                "description": data.description,
                "corrective_action_raw": data.corrective_action_raw,
                "corrective_action_refined": data.corrective_action_refined,
                "sign_on_at": data.sign_on_at,
                "sign_off_at": data.sign_off_at,
                "downtime_minutes": data.downtime_minutes,
                "five_whys_triggered": data.five_whys_triggered,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data
