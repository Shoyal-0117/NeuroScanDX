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
from backend.database import open_database
from backend.routes import accounts, admin, health, log, machines, patients, predict
from backend.schemas.prediction import DISCLAIMER
from backend.services.inference import Pipeline
from backend.services.preprocessing import InvalidImageError
from backend.services.rate_limit import RateLimiter
from backend.services.receiver import Receiver
from backend.services.validation import MAX_BYTES

logger = logging.getLogger("uvicorn.error")

LOGIN_TRIES_PER_MINUTE = 10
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
        app.state.engine = open_database(settings.database_url)
        listener = None
        if settings.dicom_port:
            receiver = Receiver(app.state.engine, app.state.pipeline, app.state.analysis_slots)
            listener = receiver.start(settings.dicom_host, settings.dicom_port)
        yield
        if listener:
            listener.shutdown()
        app.state.engine.dispose()

    app = FastAPI(title="NeuroScanDX", description=DISCLAIMER, lifespan=lifespan)
    app.state.settings = settings
    app.state.login_limiter = RateLimiter(LOGIN_TRIES_PER_MINUTE)
    app.state.rate_limiter = RateLimiter(settings.requests_per_minute)
    # Others wait for their turn. This keeps memory use predictable on a small server.
    app.state.analysis_slots = threading.Semaphore(settings.analyses_at_once)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        # A browser always names the website a form comes from. Refuse other websites.
        origin = request.headers.get("origin")
        if request.method != "GET" and origin and origin != settings.frontend_origin:
            return JSONResponse({"detail": "This website may not use the API."}, 403)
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
        allow_credentials=True,  # lets the page send the login cookie
        allow_methods=["GET", "POST"],
    )

    @app.exception_handler(InvalidImageError)
    async def invalid_image(request: Request, error: InvalidImageError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 400)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        if request.url.path in ("/predict", "/report"):
            return JSONResponse({"detail": "Send one image in the form field 'file'."}, 400)
        # Name the fields only. The values could contain a password.
        fields = [str(problem["loc"][-1]).replace("_", " ") for problem in error.errors()]
        return JSONResponse({"detail": f"Please check: {', '.join(fields)}."}, 400)

    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(predict.router)
    app.include_router(patients.router)
    app.include_router(machines.router)
    app.include_router(log.router)
    app.include_router(admin.router)
    return app


app = create_app()
