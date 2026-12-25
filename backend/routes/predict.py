from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile

from backend.database import Action, User, write_log
from backend.schemas.prediction import (
    CLASS_TITLES,
    ErrorMessage,
    Prediction,
    TumorBox,
    format_probability,
)
from backend.services.access import Analyst, Database
from backend.services.boxes import find_boxes
from backend.services.inference import PipelineResult
from backend.services.rendering import render_heatmap, render_mask, render_scan
from backend.services.report import build_report
from backend.services.uploads import Upload, read_upload
from backend.services.validation import MAX_BYTES

LOW_CONFIDENCE_WARNING = "The model is not confident about this result."
DISAGREEMENT_WARNING = "The classifier predicts a tumor, but the outline step did not find one."

errors = {code: {"model": ErrorMessage} for code in (400, 401, 403, 429)}
router = APIRouter(responses=errors)


def analyze(
    request: Request, file: UploadFile, user: User, database: Database, action: Action
) -> tuple[bytes, Upload, PipelineResult]:
    """Check the file, run the models, and write one line in the usage log either way.

    The log holds the answer, never the scan or its file name, which could contain a patient name.
    """
    if not request.app.state.rate_limiter.allow(f"user {user.id}"):
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    # One extra byte is enough to see that the file is over the limit.
    data = file.file.read(MAX_BYTES + 1)
    try:
        with request.app.state.analysis_slots:
            upload = read_upload(data)
            result = request.app.state.pipeline.run_pipeline(upload.grey)
    except Exception:
        write_log(database, Action.ANALYSIS_FAILED, user)
        database.commit()
        raise
    write_log(
        database,
        action,
        user,
        f"{CLASS_TITLES[result.label]}, {format_probability(result.confidence)}",
    )
    database.commit()
    return data, upload, result


def get_warnings(result: PipelineResult) -> list[str]:
    warnings = []
    if result.low_confidence:
        warnings.append(LOW_CONFIDENCE_WARNING)
    if result.tumor_not_located:
        warnings.append(DISAGREEMENT_WARNING)
    return warnings


# Plain functions, not async: FastAPI runs them in a worker thread, so one analysis does not
# block other requests.
@router.post("/predict")
def predict(request: Request, file: UploadFile, user: Analyst, database: Database) -> Prediction:
    """Analyse one brain MRI slice: DICOM, PNG or JPEG. The upload is not stored."""
    _, upload, result = analyze(request, file, user, database, Action.ANALYZED)
    return Prediction(
        label=result.label,
        confidence=result.confidence,
        probabilities=result.probabilities,
        tumor_share=None if result.mask is None else float(result.mask.mean()),
        tumor_boxes=[TumorBox.model_validate(box) for box in find_boxes(result.mask)],
        image_width=upload.grey.shape[1],
        image_height=upload.grey.shape[0],
        warnings=get_warnings(result),
        details=upload.details,
        image_png=render_scan(upload.grey),
        heatmap_png=render_heatmap(result.heatmap),
        mask_png=None if result.mask is None else render_mask(result.mask),
    )


@router.post("/report", response_class=Response)
def report(request: Request, file: UploadFile, user: Analyst, database: Database) -> Response:
    """Analyse the scan again and return a PDF summary.

    Nothing is stored, so the browser sends the scan a second time. The models always give the same
    answer for the same scan, and numbers sent by a browser could have been changed.
    """
    _, upload, result = analyze(request, file, user, database, Action.DOWNLOADED)
    pdf = build_report(
        upload.grey,
        result,
        get_warnings(result),
        user=user,
        time=datetime.now().astimezone(),
        model_version=request.app.state.pipeline.version,
    )
    headers = {"Content-Disposition": 'attachment; filename="neuroscandx-summary.pdf"'}
    return Response(pdf, media_type="application/pdf", headers=headers)
