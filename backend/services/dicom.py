"""Read DICOM, the format of MRI machines: one image plus details of the patient and the scan."""

import io
import re
import warnings
from datetime import date, datetime

import numpy as np
import pydicom
from pydicom.dataset import Dataset
from pydicom.pixels import apply_modality_lut, apply_voi_lut
from pydicom.uid import DeflatedExplicitVRLittleEndian

from backend.schemas.patients import ScanDetails
from backend.services.preprocessing import MAX_PIXELS, MIN_SIDE, InvalidImageError

HEAD_WORDS = ("HEAD", "BRAIN", "SKULL", "NEURO", "PITUITARY")
COMPRESSED = (
    "This DICOM file is compressed in a way that the app can't read. Export it without compression."
)
SEXES = {"F": "female", "M": "male", "O": "other"}


def is_dicom(data: bytes) -> bool:
    return data[128:132] == b"DICM"


def read_dicom(data: bytes) -> tuple[np.ndarray, ScanDetails]:
    """Return the slice as greyscale 0 to 255, and the details that the file carries."""
    # A zipped file is unpacked while it is opened, before any size check. A tiny upload could
    # unpack to gigabytes and fill the memory, so this rare kind is refused first.
    if DeflatedExplicitVRLittleEndian.encode() in data:
        raise InvalidImageError(COMPRESSED)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # many machines write slightly irregular values
            dataset = pydicom.dcmread(io.BytesIO(data))
            _check(dataset)
            return _to_grey(dataset), read_details(dataset)
    except InvalidImageError:
        raise
    except Exception as error:
        # pydicom raises many kinds of errors for damaged files.
        raise InvalidImageError("The DICOM file is damaged or incomplete.") from error


def _check(dataset: Dataset) -> None:
    if dataset.get("Modality") != "MR":
        raise InvalidImageError("This DICOM file is not an MRI scan.")
    body_part = _text(dataset, "BodyPartExamined", 40).upper()
    if body_part and not any(word in body_part for word in HEAD_WORDS):
        raise InvalidImageError(
            f"This scan shows: {body_part.lower()}. The model only knows brains."
        )
    if "PixelData" not in dataset:
        raise InvalidImageError("This DICOM file holds no image.")
    if int(dataset.get("NumberOfFrames") or 1) > 1:
        raise InvalidImageError("This file holds several slices. Export a single slice.")
    if not str(dataset.get("PhotometricInterpretation", "")).startswith("MONOCHROME"):
        raise InvalidImageError("This DICOM file is not a greyscale scan.")
    # Checked before decoding, so a huge image is refused cheaply.
    if dataset.Rows * dataset.Columns > MAX_PIXELS:
        raise InvalidImageError("The image is too large.")
    if min(dataset.Rows, dataset.Columns) < MIN_SIDE:
        raise InvalidImageError("The image is too small.")


def _to_grey(dataset: Dataset) -> np.ndarray:
    try:
        raw = dataset.pixel_array
    except (RuntimeError, NotImplementedError) as error:
        raise InvalidImageError(COMPRESSED) from error
    values = apply_modality_lut(raw, dataset)
    if "WindowWidth" in dataset or "VOILUTSequence" in dataset:
        # The brightness range that the machine suggests for viewing.
        values = apply_voi_lut(values, dataset, index=0).astype(np.float32)
        low, high = values.min(), values.max()
    else:
        values = values.astype(np.float32)
        low, high = np.percentile(values, (0.5, 99.5))
    if high <= low:
        return np.zeros(values.shape, dtype=np.uint8)
    grey = ((values - low) / (high - low)).clip(0, 1)
    if dataset.PhotometricInterpretation == "MONOCHROME1":  # stored with white as zero
        grey = 1 - grey
    return (grey * 255).round().astype(np.uint8)


def read_details(dataset: Dataset) -> ScanDetails:
    scan_date = _date(dataset, "StudyDate") or _date(dataset, "AcquisitionDate")
    conditions = [
        _text(dataset, field, 300)
        for field in ("MedicalAlerts", "Allergies", "AdditionalPatientHistory")
    ]
    weight = _number(dataset, "PatientWeight")
    return ScanDetails(
        number=_text(dataset, "PatientID", 60),
        name=_person(dataset, "PatientName"),
        sex=SEXES.get(_text(dataset, "PatientSex", 1).upper(), ""),
        age=_age(dataset, scan_date),
        weight_kg=round(weight, 1) if weight and 0.3 <= weight <= 500 else None,
        conditions="; ".join(part for part in conditions if part)[:500],
        referred_by=_person(dataset, "ReferringPhysicianName"),
        scan_date=scan_date,
        body_part=_text(dataset, "BodyPartExamined", 40).capitalize(),
    )


def _clean(text: str, length: int) -> str:
    """One line without control characters. The text comes from outside, so do not trust it."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:length].strip()


def _text(dataset: Dataset, field: str, length: int) -> str:
    value = dataset.get(field)
    if value is None:
        return ""
    if isinstance(value, pydicom.multival.MultiValue):
        value = ", ".join(str(part) for part in value)
    return _clean(str(value), length)


def _person(dataset: Dataset, field: str) -> str:
    """DICOM stores "Rao^Meera^^Dr". Return "Dr Meera Rao"."""
    value = dataset.get(field)
    if not value:
        return ""
    # Names can come in up to three scripts, separated by "=". The first is the main one.
    parts = (str(value).split("=")[0].split("^") + [""] * 5)[:5]
    family, given, middle, prefix, suffix = parts
    return _clean(" ".join((prefix, given, middle, family, suffix)), 80)


def _date(dataset: Dataset, field: str) -> date | None:
    try:
        return datetime.strptime(str(dataset.get(field) or ""), "%Y%m%d").date()
    except ValueError:
        return None


def _number(dataset: Dataset, field: str) -> float | None:
    try:
        return float(dataset.get(field))
    except (TypeError, ValueError):
        return None


def _age(dataset: Dataset, scan_date: date | None) -> int | None:
    """Age in full years at the time of the scan."""
    match = re.fullmatch(r"(\d{3})([YMWD])", _text(dataset, "PatientAge", 4))
    if match:
        years = int(match[1]) if match[2] == "Y" else int(match[1]) // 12 * (match[2] == "M")
        return years if years <= 120 else None
    born = _date(dataset, "PatientBirthDate")
    if not born or not scan_date or born > scan_date:
        return None
    had_birthday = (scan_date.month, scan_date.day) >= (born.month, born.day)
    years = scan_date.year - born.year - (not had_birthday)
    return years if years <= 120 else None
