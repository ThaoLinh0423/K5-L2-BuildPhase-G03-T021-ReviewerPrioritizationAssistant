from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CLASS_NAMES = {
    "person",
    "rider",
    "bike",
    "motor",
    "car",
    "truck",
    "bus",
    "traffic light",
    "traffic sign",
    "bicycle",
    "motorcycle",
    "train",
}
ERROR_CODES = {"MISSING", "EXTRA", "CLASS", "LOOSE"}
BOX_STATUSES = ERROR_CODES | {"OK"}
REVIEW_STATUSES = {"confirmed", "edited", "skipped"}

IMAGE_ID_PATTERN = r"^[a-z0-9]{8}-[a-z0-9]{8}$"
BOX_ID_PATTERN = r"^[A-Za-z0-9_.:-]{1,80}$"
IMAGE_PATH_PATTERN = r"^images/[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png)$"


def finite_number(value: Any, *, minimum: float | None = None, maximum: float | None = None, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    if minimum is not None and number < minimum:
        raise ValueError(f"{field} is below minimum")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field} is above maximum")
    return number


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    coordinates: list[float] = Field(min_length=4, max_length=4)
    confidence: float | None = None

    @field_validator("category")
    @classmethod
    def valid_category(cls, value: str) -> str:
        if value not in CLASS_NAMES:
            raise ValueError("unsupported category")
        return value

    @field_validator("coordinates")
    @classmethod
    def valid_coordinates(cls, value: list[float]) -> list[float]:
        if len(value) != 4:
            raise ValueError("coordinates must contain four values")
        for item in value:
            finite_number(item, minimum=0.0, maximum=1.0, field="coordinate")
        x1, y1, x2, y2 = value
        if x1 >= x2 or y1 >= y2:
            raise ValueError("invalid normalized box area")
        return [float(item) for item in value]

    @field_validator("confidence")
    @classmethod
    def valid_confidence(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return finite_number(value, minimum=0.0, maximum=1.0, field="confidence")


class Box(BaseModel):
    model_config = ConfigDict(extra="forbid")

    box_id: str = Field(pattern=BOX_ID_PATTERN)
    status: Literal["MISSING", "EXTRA", "CLASS", "LOOSE", "OK"]
    error_probability: float
    impact_weight: float
    original: Label | None = None
    predicted: Label | None = None
    description: str | None = Field(default=None, max_length=500)

    @field_validator("error_probability")
    @classmethod
    def valid_probability(cls, value: float) -> float:
        return finite_number(value, minimum=0.0, maximum=1.0, field="error_probability")

    @field_validator("impact_weight")
    @classmethod
    def valid_impact(cls, value: float) -> float:
        return finite_number(value, minimum=0.0, maximum=10.0, field="impact_weight")

    @model_validator(mode="after")
    def evidence_present(self) -> "Box":
        if self.original is None and self.predicted is None:
            raise ValueError("box needs original or predicted evidence")
        if self.status == "MISSING" and self.predicted is None:
            raise ValueError("MISSING requires predicted evidence")
        if self.status == "EXTRA" and self.original is None:
            raise ValueError("EXTRA requires original evidence")
        if self.status in {"CLASS", "LOOSE"} and (self.original is None or self.predicted is None):
            raise ValueError(f"{self.status} requires original and predicted evidence")
        return self


class ImageRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_id: str = Field(pattern=IMAGE_ID_PATTERN)
    image_path: str = Field(pattern=IMAGE_PATH_PATTERN)
    width: int = Field(gt=0, le=100000)
    height: int = Field(gt=0, le=100000)
    original_order: int = Field(ge=0)
    risk_score: float
    safety_score: float
    calibrated_probability: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    boxes: list[Box] = Field(default_factory=list)

    @field_validator("risk_score", "safety_score")
    @classmethod
    def valid_scores(cls, value: float) -> float:
        return finite_number(value, minimum=0.0, maximum=10.0, field="score")

    @field_validator("calibrated_probability")
    @classmethod
    def valid_calibration(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return finite_number(value, minimum=0.0, maximum=1.0, field="calibrated_probability")

    @field_validator("image_path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        if ".." in value or value.startswith(("/", "\\")) or ":" in value:
            raise ValueError("unsafe image path")
        if not value.startswith("images/"):
            raise ValueError("image path must stay under images/")
        return value

    @model_validator(mode="after")
    def unique_boxes(self) -> "ImageRecord":
        ids = [box.box_id for box in self.boxes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate box_id in image")
        return self


class QueueData(BaseModel):
    __slots__ = ("_queue_digest",)

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(pattern=r"^2\.1-real$")
    dataset: Literal["BDD100K"]
    split: str = Field(min_length=1, max_length=40)
    coordinate_format: Literal["xyxy_normalized"]
    total_images: int = Field(ge=1)
    images: list[ImageRecord] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self) -> "QueueData":
        if self.total_images != len(self.images):
            raise ValueError("total_images does not match images")
        ids = [image.image_id for image in self.images]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate image_id")
        return self


class ReviewedError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Literal["MISSING", "EXTRA", "CLASS", "LOOSE"]
    box_id: str | None = Field(default=None, pattern=BOX_ID_PATTERN)


class ReviewedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_id: str = Field(pattern=IMAGE_ID_PATTERN)
    review_status: Literal["confirmed", "edited", "skipped"]
    duration_ms: float | None = None
    confirmed_errors: list[ReviewedError] = Field(default_factory=list)

    @field_validator("duration_ms")
    @classmethod
    def valid_duration(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return finite_number(value, minimum=0.0, maximum=86400000.0, field="duration_ms")


class AgentResponse(BaseModel):
    status: Literal["ok", "unavailable", "insufficient_evidence", "rejected"]
    tool: str
    data: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    mode: str = "fallback"
