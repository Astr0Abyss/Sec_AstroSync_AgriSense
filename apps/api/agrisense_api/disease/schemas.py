from __future__ import annotations

from typing import Literal
from uuid import UUID

from agrisense_api.schemas.common import APIModel


class DiseasePrediction(APIModel):
    label: str
    display_name: str
    crop: str
    condition: str
    confidence: float
    confidence_percent: int


class DiseaseModelInfo(APIModel):
    name: str = "MobileNetV3 Small"
    input_size: int = 224
    number_of_classes: int = 16


class DiseaseScreeningResult(APIModel):
    plan_id: UUID | None
    expected_crop: str | None
    crop_matches_plan: bool | None
    top_prediction: DiseasePrediction
    alternatives: list[DiseasePrediction]
    severity: Literal["healthy", "watch", "urgent"]
    summary: str
    recommended_action: str
    requires_another_photo: bool
    reply: str
    safety_note: str
    image_stored: Literal[False] = False
    model: DiseaseModelInfo
