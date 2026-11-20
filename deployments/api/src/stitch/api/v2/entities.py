from typing import Literal
from datetime import datetime
from pydantic import BaseModel


class Merge(BaseModel):
    id: int
    resource_ids: list[int]
    status: Literal["pending", "complete"]
    review_notes: str | None = None
    created: datetime
    updated: datetime
    created_by_id: int
    last_updated_by_id: int
    reviewed_at: datetime | None = None
    reviewed_by_id: int | None = None


class MergeCreate(BaseModel):
    resource_ids: list[int]
