"""The shape of the API's replies."""

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.patients import ScanDetails

DISCLAIMER = "Academic demo, not a diagnostic tool. Do not use it for medical decisions."
CLASS_TITLES = {
    "glioma": "Glioma",
    "meningioma": "Meningioma",
    "notumor": "No tumor",
    "pituitary": "Pituitary tumor",
}


def format_probability(value: float) -> str:
    """One decimal, and never "100%", because the model is never certain."""
    return "over 99.9%" if value > 0.999 else f"{value:.1%}"


class TumorBox(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    x: int
    y: int
    width: int
    height: int


class Prediction(BaseModel):
    label: str = Field(description="glioma, meningioma, notumor or pituitary")
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    tumor_share: float | None = Field(
        description="Outlined area as a share of the image. Null if no tumor was predicted"
    )
    tumor_boxes: list[TumorBox] = Field(
        description="Boxes around the outlined regions, in pixels. Empty if nothing was outlined"
    )
    image_width: int = Field(description="Size of the uploaded image, which the boxes refer to")
    image_height: int
    warnings: list[str]
    details: ScanDetails | None = Field(
        description="Patient and scan details from a DICOM file. Null for PNG and JPEG"
    )
    image_png: str = Field(description="The scan as a base64 PNG")
    heatmap_png: str = Field(description="Transparent Grad-CAM layer as a base64 PNG")
    mask_png: str | None = Field(description="Transparent tumor layer as a base64 PNG, or null")
    disclaimer: str = DISCLAIMER


class Health(BaseModel):
    status: str
    device: str
    classifier: str


class ErrorMessage(BaseModel):
    detail: str
