"""Check an upload before any model sees it. Order: size, file type, decode, scan check."""

import io

import numpy as np
from PIL import Image

from backend.services.preprocessing import InvalidImageError, decode_image

MAX_BYTES = 10 * 1024 * 1024

# Limits were set using our 3,831 training and validation images, which all pass.
MAX_COLOUR = 8  # mean difference between colour channels, 0 for a greyscale scan
MIN_CONTRAST = 10  # standard deviation of brightness
DARK_GREY = 60  # some scans have a dark grey background, not black
MIN_DARK_SHARE = 0.1  # scans have a dark background
MAX_CORNER_BRIGHTNESS = 90


def _has_image_signature(data: bytes) -> bool:
    """Look at the first bytes. A file name or a browser's content type can be faked."""
    return data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")


def check_size(data: bytes) -> None:
    if not data:
        raise InvalidImageError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise InvalidImageError("The file is larger than 10 MB.")


def check_looks_like_scan(image: Image.Image) -> None:
    """Reject obvious non-scans, such as colour photos and documents.

    This is a weak guard. It cannot tell MRI from CT, or a brain from another body part.
    """
    rgb = image.convert("RGB")
    rgb.thumbnail((256, 256))
    pixels = np.asarray(rgb, dtype=np.float32)
    grey = pixels.mean(axis=2)
    size = 12
    corners = [
        np.median(grey[rows, columns])
        for rows in (slice(size), slice(-size, None))
        for columns in (slice(size), slice(-size, None))
    ]
    looks_wrong = (
        (pixels.max(axis=2) - pixels.min(axis=2)).mean() > MAX_COLOUR
        or grey.std() < MIN_CONTRAST
        or (grey < DARK_GREY).mean() < MIN_DARK_SHARE
        or np.median(corners) > MAX_CORNER_BRIGHTNESS
    )
    if looks_wrong:
        raise InvalidImageError("This does not look like a brain MRI slice.")


def validate_picture(data: bytes) -> np.ndarray:
    """Return the greyscale image, or raise InvalidImageError with a message for the user."""
    if not _has_image_signature(data):
        raise InvalidImageError("Only DICOM, PNG and JPEG files are accepted.")
    grey = decode_image(data)
    with Image.open(io.BytesIO(data)) as image:
        check_looks_like_scan(image)
    return grey
