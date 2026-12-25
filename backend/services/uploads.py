"""Turn any accepted upload into a greyscale slice, plus patient details if the file has them."""

from typing import NamedTuple

import numpy as np
from PIL import Image

from backend.schemas.patients import ScanDetails
from backend.services.dicom import is_dicom, read_dicom
from backend.services.validation import check_looks_like_scan, check_size, validate_picture


class Upload(NamedTuple):
    grey: np.ndarray
    details: ScanDetails | None  # None for PNG and JPEG, which carry no patient details


def read_upload(data: bytes) -> Upload:
    """Raise InvalidImageError with a message for the user if the file cannot be used."""
    check_size(data)
    if not is_dicom(data):
        return Upload(validate_picture(data), None)
    grey, details = read_dicom(data)
    check_looks_like_scan(Image.fromarray(grey))
    return Upload(grey, details)
