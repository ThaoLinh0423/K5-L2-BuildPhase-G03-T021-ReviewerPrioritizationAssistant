"""Pydantic schemas khớp Data Contract TV3 -> TV4."""

from typing import Literal
from pydantic import BaseModel, Field

BoxStatus = Literal["OK", "MISSING", "EXTRA", "CLASS", "LOOSE"]


class OverlayBox(BaseModel):
    coordinates: list[float] = Field(..., min_length=4, max_length=4)
    status: BoxStatus
    color_code: str
    description: str
    category_name: str | None = None


class QueueImageItem(BaseModel):
    image_id: str
    image_path: str
    risk_score: float = Field(..., ge=0.0, le=1.0)
    safety_score: float = Field(..., ge=0.0)
    boxes: list[OverlayBox] = Field(default_factory=list)


class ReviewActionLog(BaseModel):
    session_id: str
    reviewer_id: str
    mode: Literal["sequential", "prioritized", "safety"]
    image_id: str
    action: Literal["approve", "edit", "delete", "skip"]
    duration_ms: int = Field(..., ge=0)
