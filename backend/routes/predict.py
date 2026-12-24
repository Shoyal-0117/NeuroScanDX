from fastapi import APIRouter, HTTPException, Request, UploadFile

from backend.schemas.prediction import ErrorMessage, Prediction
from backend.services.rendering import render_heatmap, render_mask, render_scan
from backend.services.validation import MAX_BYTES, validate_upload

router = APIRouter()

LOW_CONFIDENCE_WARNING = "The model is not confident about this result."
DISAGREEMENT_WARNING = "The classifier predicts a tumor, but the outline step did not find one."


# A plain function, not async: FastAPI runs it in a worker thread, so one analysis does not
# block other requests.
@router.post(
    "/predict",
    responses={400: {"model": ErrorMessage}, 429: {"model": ErrorMessage}},
)
def predict(request: Request, file: UploadFile) -> Prediction:
    """Analyse one PNG or JPEG brain MRI slice. The upload is not stored."""
    address = request.client.host if request.client else "unknown"
    if not request.app.state.rate_limiter.allow(address):
        raise HTTPException(429, "Too many requests. Please wait a minute.")

    # One extra byte is enough to see that the file is over the limit.
    data = file.file.read(MAX_BYTES + 1)
    with request.app.state.analysis_slots:
        grey = validate_upload(data)
        result = request.app.state.pipeline.run_pipeline(grey)

    warnings = []
    if result.low_confidence:
        warnings.append(LOW_CONFIDENCE_WARNING)
    if result.tumor_not_located:
        warnings.append(DISAGREEMENT_WARNING)
    return Prediction(
        label=result.label,
        confidence=result.confidence,
        probabilities=result.probabilities,
        tumor_share=None if result.mask is None else float(result.mask.mean()),
        warnings=warnings,
        image_png=render_scan(grey),
        heatmap_png=render_heatmap(result.heatmap),
        mask_png=None if result.mask is None else render_mask(result.mask),
    )
