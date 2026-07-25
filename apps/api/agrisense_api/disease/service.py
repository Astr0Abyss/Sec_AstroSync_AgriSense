from __future__ import annotations

import io
import threading
from importlib import import_module
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from agrisense_api.disease.schemas import (
    DiseaseModelInfo,
    DiseasePrediction,
    DiseaseScreeningResult,
)

LABELS = (
    "Apple_Black_Rot",
    "Apple_healthy",
    "Corn_Common_Rust",
    "Corn_healthy",
    "Grape_Black_rot",
    "Grasp_healthy",
    "Potato_Late_Blight",
    "Potato_healthy",
    "Rice_Neck_Blast",
    "Rice_healthy",
    "Strawberry_Leaf_Scroch",
    "Strawberry_healthy",
    "Tomato_Bacterial_Spot",
    "Tomato_healthy",
    "Wheat_Brown_Rust",
    "Wheat_Healthy",
)
Severity = Literal["healthy", "watch", "urgent"]
GUIDANCE: dict[str, tuple[str, str, Severity]] = {
    "Apple_Black_Rot": (
        "The leaf matches the visual pattern of apple black rot.",
        "Remove infected material, improve airflow, and ask a local crop "
        "specialist about treatment timing.",
        "urgent",
    ),
    "Corn_Common_Rust": (
        "The leaf matches the visual pattern of common corn rust.",
        "Monitor spread and seek local advice if infection reaches upper leaves early.",
        "watch",
    ),
    "Grape_Black_rot": (
        "The leaf matches the visual pattern of grape black rot.",
        "Remove infected tissue and review preventive treatment with an agricultural specialist.",
        "urgent",
    ),
    "Potato_Late_Blight": (
        "The leaf matches the visual pattern of potato late blight.",
        "Isolate affected plants, avoid overhead watering, and contact an "
        "agricultural advisor promptly.",
        "urgent",
    ),
    "Rice_Neck_Blast": (
        "The plant matches the visual pattern of rice neck blast.",
        "Review nitrogen and water management and seek immediate local disease-control guidance.",
        "urgent",
    ),
    "Strawberry_Leaf_Scroch": (
        "The leaf matches the visual pattern of strawberry leaf scorch.",
        "Remove badly affected leaves, keep foliage dry, and improve plant spacing and sanitation.",
        "watch",
    ),
    "Tomato_Bacterial_Spot": (
        "The leaf matches the visual pattern of tomato bacterial spot.",
        "Avoid handling wet plants, sanitize tools, and consult a local "
        "specialist before treatment.",
        "urgent",
    ),
    "Wheat_Brown_Rust": (
        "The leaf matches the visual pattern of wheat brown rust.",
        "Assess crop stage and spread, then consult local guidance for "
        "treatment or resistant varieties.",
        "watch",
    ),
}
IMAGE_SIZE = 224
MODEL_PATH = Path(__file__).resolve().parent / "models" / "crop-disease-mobilenetv3.onnx"


def _dependencies() -> tuple[Any, Any, Any, Any, type[Exception]]:
    try:
        np = import_module("numpy")
        ort = import_module("onnxruntime")
        image_module = import_module("PIL.Image")
        image_ops = import_module("PIL.ImageOps")
        unidentified = import_module("PIL").UnidentifiedImageError
    except (ImportError, AttributeError) as exc:
        raise RuntimeError("Crop disease screening dependencies are unavailable.") from exc
    return np, ort, image_module, image_ops, unidentified


class DiseaseClassifier:
    def __init__(self, confidence_threshold: float = 0.70) -> None:
        self._confidence_threshold = confidence_threshold
        self._session: Any | None = None
        self._lock = threading.Lock()

    def _get_session(self) -> Any:
        if self._session is not None:
            return self._session
        with self._lock:
            if self._session is None:
                if not MODEL_PATH.is_file():
                    raise RuntimeError("The crop disease model is unavailable.")
                _, ort, _, _, _ = _dependencies()
                self._session = ort.InferenceSession(
                    str(MODEL_PATH),
                    providers=["CPUExecutionProvider"],
                )
        return self._session

    def classify(
        self,
        image_bytes: bytes,
        *,
        plan_id: UUID | None = None,
        expected_crop: str | None = None,
    ) -> DiseaseScreeningResult:
        np, _, _, _, _ = _dependencies()
        tensor = _preprocess(image_bytes)
        session = self._get_session()
        input_name = session.get_inputs()[0].name
        output_name = session.get_outputs()[0].name
        probabilities = np.asarray(
            session.run([output_name], {input_name: tensor})[0][0],
            dtype=np.float32,
        )
        if probabilities.shape != (len(LABELS),):
            raise RuntimeError("The crop disease model returned an invalid result.")
        ranked = np.argsort(probabilities)[::-1][:3]
        predictions = [
            _prediction(LABELS[int(index)], float(probabilities[int(index)])) for index in ranked
        ]
        top = predictions[0]
        healthy = "healthy" in top.label.casefold()
        severity: Severity
        if healthy:
            summary = f"No trained disease pattern was detected on this {top.crop.lower()} leaf."
            action = "Continue routine monitoring, balanced nutrition, and good watering practices."
            severity = "healthy"
        else:
            summary, action, severity = GUIDANCE.get(
                top.label,
                (
                    "The image matches a disease pattern recognized by the classifier.",
                    "Confirm this result with a local agricultural specialist "
                    "before applying treatment.",
                    "watch",
                ),
            )
        low_confidence = top.confidence < self._confidence_threshold
        crop_match = _crop_matches(expected_crop, top.crop) if expected_crop else None
        if crop_match is False:
            low_confidence = True
            summary = (
                f"The classifier matched {top.crop}, but this saved plan is for {expected_crop}. "
                "The photo may show an unsupported crop or may need to be retaken."
            )
        reply = _reply(top, summary, action, severity, low_confidence)
        return DiseaseScreeningResult(
            plan_id=plan_id,
            expected_crop=expected_crop,
            crop_matches_plan=crop_match,
            top_prediction=top,
            alternatives=predictions[1:],
            severity=severity,
            summary=summary,
            recommended_action=action,
            requires_another_photo=low_confidence,
            reply=reply,
            safety_note=(
                "This is an AI screening result, not a laboratory diagnosis. Confirm disease "
                "and treatment with a local agricultural expert before using chemicals."
            ),
            image_stored=False,
            model=DiseaseModelInfo(),
        )


def _preprocess(image_bytes: bytes) -> Any:
    np, _, image_module, image_ops, unidentified_image_error = _dependencies()
    image_mean = np.asarray([0.485, 0.456, 0.406], dtype=np.float32)
    image_std = np.asarray([0.229, 0.224, 0.225], dtype=np.float32)
    try:
        with image_module.open(io.BytesIO(image_bytes)) as source:
            if source.width * source.height > 25_000_000:
                raise ValueError("The image dimensions are too large.")
            image = image_ops.exif_transpose(source).convert("RGB")
    except (unidentified_image_error, OSError) as exc:
        raise ValueError("Please upload a valid JPG, PNG, or WEBP image.") from exc
    width, height = image.size
    scale = max(IMAGE_SIZE / width, IMAGE_SIZE / height)
    resized = image.resize(
        (round(width * scale), round(height * scale)),
        image_module.Resampling.BILINEAR,
    )
    left = (resized.width - IMAGE_SIZE) // 2
    top = (resized.height - IMAGE_SIZE) // 2
    cropped = resized.crop((left, top, left + IMAGE_SIZE, top + IMAGE_SIZE))
    values = np.asarray(cropped, dtype=np.float32) / 255.0
    normalized = (values - image_mean) / image_std
    return np.transpose(normalized, (2, 0, 1))[None, ...].astype(np.float32)


def _prediction(label: str, confidence: float) -> DiseasePrediction:
    display_name = (
        label.replace("Grasp", "Grape")
        .replace("Scroch", "Scorch")
        .replace("_", " ")
        .replace("healthy", "Healthy")
    )
    crop, _, condition = display_name.partition(" ")
    return DiseasePrediction(
        label=label,
        display_name=display_name,
        crop=crop,
        condition=condition or "Unknown",
        confidence=confidence,
        confidence_percent=round(confidence * 100),
    )


def _crop_matches(expected: str, predicted: str) -> bool:
    expected_value = expected.casefold()
    predicted_value = predicted.casefold()
    aliases = {"maize": "corn", "aman rice": "rice", "boro rice": "rice", "aus rice": "rice"}
    expected_value = aliases.get(expected_value, expected_value)
    return predicted_value in expected_value or expected_value in predicted_value


def _reply(
    prediction: DiseasePrediction,
    summary: str,
    action: str,
    severity: Severity,
    low_confidence: bool,
) -> str:
    if low_confidence:
        return (
            f"My closest match is {prediction.display_name} at "
            f"{prediction.confidence_percent}% confidence, but I cannot screen it reliably. "
            "Please send another close, well-lit photo showing one leaf."
        )
    opening = (
        f"The {prediction.crop.lower()} leaf appears healthy"
        if severity == "healthy"
        else f"The image most closely matches {prediction.display_name}"
    )
    return (
        f"{opening} ({prediction.confidence_percent}% confidence). {summary} {action} "
        "This is an AI screening result, not a laboratory diagnosis."
    )


classifier = DiseaseClassifier()
