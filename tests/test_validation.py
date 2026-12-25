"""Phase 7: uploads are checked before any model runs."""

import io

import numpy as np
import pytest
from PIL import Image

from backend.services.preprocessing import InvalidImageError
from backend.services.uploads import read_upload
from backend.services.validation import MAX_BYTES


def png(pixels: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(pixels.astype(np.uint8)).save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture
def scan():
    """A textured bright disc on black, roughly like an axial slice."""
    rows, columns = np.mgrid[:200, :200]
    disc = (rows - 100) ** 2 + (columns - 100) ** 2 < 80**2
    return disc * np.random.default_rng(0).integers(60, 160, (200, 200))


def test_scan_is_accepted(scan):
    assert read_upload(png(scan)).grey.shape == (200, 200)


def colour_photo():
    return png(np.random.default_rng(0).integers(0, 255, (200, 200, 3)))


def document():
    page = np.full((200, 200), 250)
    page[40:160:10, 30:170] = 20
    return png(page)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "empty"),
        (b"\x89PNG\r\n\x1a\n" + bytes(MAX_BYTES), "larger than 10 MB"),
        (b"GIF89a....", "Only DICOM, PNG and JPEG"),
        (b"<script>alert(1)</script>", "Only DICOM, PNG and JPEG"),
        (b"\xff\xd8\xff broken", "not a readable"),
        (colour_photo(), "does not look like"),
        (document(), "does not look like"),
        (png(np.zeros((200, 200))), "does not look like"),
    ],
    ids=["empty", "too big", "gif", "script", "broken", "colour photo", "document", "blank"],
)
def test_bad_uploads_are_rejected(data, message):
    with pytest.raises(InvalidImageError, match=message):
        read_upload(data)
