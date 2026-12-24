"""The NeuroScanDX API. Run from the project root:  uvicorn backend.main:app --reload"""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import Settings
from backend.routes import health, predict
from backend.schemas.prediction import DISCLAIMER
from backend.services.inference import Pipeline
from backend.services.preprocessing import InvalidImageError
from backend.services.rate_limit import RateLimiter
from backend.services.validation import MAX_BYTES

logger = logging.getLogger("uvicorn.error")

FORM_OVERHEAD = 10_000  # bytes that a form adds around the file


def create_app(settings: Settings | None = None, pipeline: Pipeline | None = None) -> FastAPI:
    """Build the app. Tests pass in their own settings and a small pipeline."""
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Loaded once at startup. A missing file stops the app here, with a clear message.
        app.state.pipeline = pipeline or Pipeline.from_files(
            settings.classifier_path, settings.segmenter_path, settings.device
        )
        yield

    app = FastAPI(title="NeuroScanDX", description=DISCLAIMER, lifespan=lifespan)
    app.state.rate_limiter = RateLimiter(settings.requests_per_minute)
    # Others wait for their turn. This keeps memory use predictable on a small server.
    app.state.analysis_slots = threading.Semaphore(settings.analyses_at_once)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        # Refused from the header, before the server reads the whole body.
        length = request.headers.get("content-length")
        if length is None and request.method == "POST":
            return JSONResponse({"detail": "The request must state its size."}, 411)
        if length and (not length.isdigit() or int(length) > MAX_BYTES + FORM_OVERHEAD):
            return JSONResponse({"detail": "The file is larger than 10 MB."}, 400)
        try:
            response = await call_next(request)
        except Exception:
            # The details go to the server log only.
            logger.exception("Unexpected error on %s", request.url.path)
            response = JSONResponse({"detail": "Something went wrong on the server."}, 500)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    # Added last, so it is outermost and error replies carry the CORS headers too.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST"],
    )

    @app.exception_handler(InvalidImageError)
    async def invalid_image(request: Request, error: InvalidImageError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 400)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Send one image in the form field 'file'."}, 400)

    app.include_router(health.router)
    app.include_router(predict.router)
    return app


app = create_app()
