from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ChatMessage(BaseModel):
    role: str   # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    work_order_id: int
    messages: list[ChatMessage]  # Full conversation so far


class ChatCitation(BaseModel):
    kind: str
    title: str
    detail: str


class ChatResponse(BaseModel):
    message: str
    model: str
    citations: list[ChatCitation] = []


class RefineRequest(BaseModel):
    work_order_id: int
    corrective_action: str


class RefineResponse(BaseModel):
    refined: str
    model: str


class FiveWhysOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_order_id: int
    why_1: str | None = None
    why_2: str | None = None
    why_3: str | None = None
    why_4: str | None = None
    why_5: str | None = None
    root_cause: str | None = None
    corrective_action_recommendation: str | None = None
    generated_by_model: str | None = None
    generated_at: datetime
