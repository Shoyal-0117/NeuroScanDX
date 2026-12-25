"""The shape of the API's replies."""

from pydantic import BaseModel, Field

DISCLAIMER = "Academic demo, not a diagnostic tool. Do not use it for medical decisions."
CLASS_TITLES = {
    "glioma": "Glioma",
    "meningioma": "Meningioma",
    "notumor": "No tumor",
    "pituitary": "Pituitary tumor",
}


class Prediction(BaseModel):
    label: str = Field(description="glioma, meningioma, notumor or pituitary")
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    tumor_share: float | None = Field(
        description="Outlined area as a share of the image. Null if no tumor was predicted"
    )
    warnings: list[str]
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
