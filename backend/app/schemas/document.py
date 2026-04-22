from datetime import datetime
from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: int
    asset_id: int
    doc_type: str
    title: str
    filename: str
    file_size_bytes: int | None
    content_hash: str | None
    indexed_at: datetime | None = None
    synced_at: datetime

    model_config = {"from_attributes": True}
