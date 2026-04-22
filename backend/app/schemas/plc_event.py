from datetime import datetime
from pydantic import BaseModel, Field


class PLCEventIngest(BaseModel):
    """Payload sent by the S7 poller edge service."""
    asset_id: str = Field(..., description="Platform asset ID (for example PLC-001; demo aliases allowed)")
    fault_code: str = Field(..., max_length=100)
    fault_description: str | None = Field(None, max_length=500)
    raw_payload: str | None = None
    occurred_at: datetime


class PLCEventOut(BaseModel):
    id: int
    asset_id: int
    fault_code: str
    fault_description: str | None
    occurred_at: datetime
    received_at: datetime
    acknowledged: bool

    model_config = {"from_attributes": True}
