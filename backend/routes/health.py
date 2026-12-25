from fastapi import APIRouter, Request

from backend.schemas.prediction import Health

router = APIRouter()


@router.get("/health")
def health(request: Request) -> Health:
    """The app only starts once both models are loaded, so any reply means it is ready."""
    pipeline = request.app.state.pipeline
    return Health(
        status="ok",
        device=str(pipeline.device),
        classifier=type(pipeline.classifier).__name__,
    )
