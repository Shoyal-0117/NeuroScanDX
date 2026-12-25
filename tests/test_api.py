"""Phase 8: the API's replies, errors and limits. Uses small fake models."""

import base64
import io
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.database import User
from backend.main import create_app
from backend.services.inference import Pipeline
from backend.services.passwords import hash_password
from backend.services.rate_limit import RateLimiter
from tests.test_inference import FakeClassifier, FakeSegmenter

PASSWORD = "correct horse battery"
ORIGIN = "http://localhost:5173"
GLIOMA, NO_TUMOR, UNSURE = [4.0, 0, 0, 0], [0, 0, 4.0, 0], [0.5, 0, 0, 0]


@contextmanager
def make_client(logits=GLIOMA, bias=-1.5, signed_in=True, **settings) -> Iterator[TestClient]:
    """A running API with its own empty database, by default used by an approved radiologist."""
    pipeline = Pipeline(FakeClassifier([float(x) for x in logits]), FakeSegmenter(bias))
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        settings = {"database_url": f"sqlite:///{Path(folder).as_posix()}/test.db", **settings}
        app = create_app(Settings(_env_file=None, **settings), pipeline)
        with TestClient(app, raise_server_exceptions=False) as client:
            if signed_in:
                add_person(client, "Reader")
                log_in(client, "Reader")
            yield client


def add_person(client: TestClient, name: str, role="radiologist", status="approved") -> None:
    with Session(client.app.state.engine) as database:
        person = User(
            name=name,
            email=f"{name.lower()}@example.com",
            password_hash=hash_password(PASSWORD),
            role=role,
            status=status,
            institution="Demo Hospital",
        )
        database.add(person)
        database.commit()


def log_in(client: TestClient, name: str, password=None):
    body = {"email": f"{name}@example.com", "password": password or PASSWORD}
    return client.post("/account/login", json=body)


@pytest.fixture
def scan() -> bytes:
    grey = np.zeros((180, 240), dtype=np.uint8)
    grey[30:150, 60:180] = 90
    grey[60:90, 100:140] = 240
    buffer = io.BytesIO()
    Image.fromarray(grey).save(buffer, "PNG")
    return buffer.getvalue()


def send(client: TestClient, data: bytes, **options):
    return client.post("/predict", files={"file": ("scan.png", data, "image/png")}, **options)


def open_png(text: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(text)))


def test_health():
    with make_client() as client:
        reply = client.get("/health")
    assert reply.status_code == 200
    assert reply.json()["status"] == "ok"


def test_tumor_reply_has_every_layer(scan):
    with make_client() as client:
        reply = send(client, scan)

    body = reply.json()
    assert reply.status_code == 200
    assert body["label"] == "glioma"
    assert body["warnings"] == []
    assert "not a diagnostic tool" in body["disclaimer"]
    assert body["tumor_share"] == pytest.approx(30 * 40 / (180 * 240), rel=0.1)
    # The bright area is at x 100 to 140 and y 60 to 90. The box adds a margin of 4 pixels.
    assert (body["image_width"], body["image_height"]) == (240, 180)
    assert list(body["tumor_boxes"][0].values()) == pytest.approx([96, 56, 48, 38], abs=4)
    for name in ("image_png", "heatmap_png", "mask_png"):
        assert open_png(body[name]).size == (240, 180)
    mask = np.asarray(open_png(body["mask_png"]))
    assert mask[75, 120, 3] > 0 and mask[10, 10, 3] == 0


def test_no_tumor_reply_has_no_mask(scan):
    with make_client(NO_TUMOR) as client:
        body = send(client, scan).json()
    assert body["label"] == "notumor"
    assert body["mask_png"] is None and body["tumor_share"] is None
    assert body["tumor_boxes"] == []


def test_doubtful_results_carry_warnings(scan):
    with make_client(UNSURE, bias=-100.0) as client:
        warnings = send(client, scan).json()["warnings"]
    assert len(warnings) == 2


def test_large_scan_gets_a_smaller_preview():
    grey = np.zeros((1500, 3000), dtype=np.uint8)
    grey[300:1200, 900:2100] = 120
    buffer = io.BytesIO()
    Image.fromarray(grey).save(buffer, "PNG")
    with make_client() as client:
        body = send(client, buffer.getvalue()).json()
    assert open_png(body["image_png"]).size == (1024, 512)


def test_bad_files_give_400_with_a_plain_message():
    with make_client() as client:
        for data in (b"", b"not an image", b"\x89PNG\r\n\x1a\nbroken"):
            reply = send(client, data)
            assert reply.status_code == 400
            assert set(reply.json()) == {"detail"}
        assert client.post("/predict").status_code == 400
        assert send(client, bytes(11 * 1024 * 1024)).json()["detail"].endswith("10 MB.")


def test_unexpected_error_reveals_nothing(scan):
    with make_client() as client:
        client.app.state.pipeline.run_pipeline = lambda grey: 1 / 0
        reply = send(client, scan, headers={"Origin": ORIGIN})
    assert reply.status_code == 500
    # Without this header the browser would hide the reply and report a connection error.
    assert reply.headers["access-control-allow-origin"] == ORIGIN
    assert "division" not in reply.text and "Traceback" not in reply.text


def test_upload_without_a_stated_size_is_refused():
    def chunks():
        yield b"endless"

    with make_client() as client:
        assert client.post("/predict", content=chunks()).status_code == 411


def test_analyses_wait_for_a_free_slot(scan):
    running, most = 0, 0
    lock = threading.Lock()
    with make_client(analyses_at_once=2) as client:
        analyse = client.app.state.pipeline.run_pipeline

        def slow(grey):
            nonlocal running, most
            with lock:
                running += 1
                most = max(most, running)
            time.sleep(0.05)
            with lock:
                running -= 1
            return analyse(grey)

        client.app.state.pipeline.run_pipeline = slow
        with ThreadPoolExecutor(6) as pool:
            replies = list(pool.map(lambda _: send(client, scan), range(6)))
    assert [reply.status_code for reply in replies] == [200] * 6
    assert most == 2


def test_replies_are_not_stored_by_browsers(scan):
    with make_client() as client:
        headers = send(client, scan).headers
    assert headers["cache-control"] == "no-store"
    assert headers["x-content-type-options"] == "nosniff"


def test_only_the_frontend_origin_is_allowed(scan):
    with make_client() as client:
        allowed = send(client, scan, headers={"Origin": ORIGIN})
        error = send(client, b"bad", headers={"Origin": ORIGIN})
        blocked = send(client, scan, headers={"Origin": "http://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == ORIGIN
    assert error.headers["access-control-allow-origin"] == ORIGIN
    assert blocked.status_code == 403
    assert "access-control-allow-origin" not in blocked.headers


def test_too_many_requests_are_refused(scan):
    with make_client(requests_per_minute=2) as client:
        codes = [send(client, scan).status_code for _ in range(3)]
        assert client.get("/health").status_code == 200
    assert codes == [200, 200, 429]


def test_rate_limit_resets_and_forgets_old_addresses():
    now = [0.0]
    limiter = RateLimiter(1, clock=lambda: now[0])
    assert limiter.allow("a") and not limiter.allow("a")
    assert limiter.allow("b")
    now[0] = 60
    assert limiter.allow("a")
    assert set(limiter.requests) == {"a"}


def test_app_does_not_start_without_model_files(tmp_path):
    settings = Settings(_env_file=None, classifier_path=tmp_path / "missing.pt")
    with pytest.raises(FileNotFoundError, match="missing.pt"), TestClient(create_app(settings)):
        pass
