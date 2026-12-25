"""Reading DICOM files. Every file here is made up, with invented patient details."""

import io
from datetime import date

import numpy as np
import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.encaps import encapsulate
from pydicom.uid import (
    DeflatedExplicitVRLittleEndian,
    ExplicitVRLittleEndian,
    JPEGLSLossless,
    MRImageStorage,
    generate_uid,
)

from backend.services.preprocessing import InvalidImageError
from backend.services.simulator import make_dicom as make_sample
from backend.services.uploads import read_upload


def make_pixels() -> np.ndarray:
    pixels = np.zeros((180, 240), dtype=np.uint16)
    pixels[30:150, 60:180] = 900
    pixels[60:90, 100:140] = 2400
    return pixels


def make_dicom(pixels: np.ndarray | None = None, syntax=ExplicitVRLittleEndian, **fields) -> bytes:
    """A small MRI file. A field set to None is left out."""
    pixels = make_pixels() if pixels is None else pixels
    values = {
        "SOPClassUID": MRImageStorage,
        "SOPInstanceUID": generate_uid(),
        "StudyInstanceUID": generate_uid(),
        "SeriesInstanceUID": generate_uid(),
        "Modality": "MR",
        "BodyPartExamined": "BRAIN",
        "PatientID": "MRN-001",
        "PatientName": "Sample^Asha",
        "PatientSex": "F",
        "PatientAge": "046Y",
        "PatientWeight": "61.5",
        "StudyDate": "20250310",
        "ReferringPhysicianName": "Example^Ravi^^Dr",
        "MedicalAlerts": "Pacemaker",
        "AdditionalPatientHistory": "Headaches since 2023",
        "Rows": pixels.shape[0],
        "Columns": pixels.shape[1],
        "SamplesPerPixel": 1,
        "PhotometricInterpretation": "MONOCHROME2",
        "BitsAllocated": 16,
        "BitsStored": 12,
        "HighBit": 11,
        "PixelRepresentation": 0,
        "PixelData": pixels.tobytes(),
    } | fields
    dataset = Dataset()
    for name, value in values.items():
        if value is not None:
            setattr(dataset, name, value)
    dataset.file_meta = FileMetaDataset()
    dataset.file_meta.TransferSyntaxUID = syntax
    dataset.file_meta.MediaStorageSOPClassUID = MRImageStorage
    dataset.file_meta.MediaStorageSOPInstanceUID = values["SOPInstanceUID"]
    if syntax.is_compressed and not syntax.is_deflated:
        dataset.PixelData = encapsulate([b"not really compressed "])
    buffer = io.BytesIO()
    dataset.save_as(buffer, enforce_file_format=True)
    return buffer.getvalue()


def test_slice_and_details_are_read():
    upload = read_upload(make_dicom())
    assert upload.grey.shape == (180, 240) and upload.grey.dtype == np.uint8
    assert upload.grey[75, 120] == 255 and upload.grey[0, 0] == 0
    assert 80 < upload.grey[40, 70] < 110  # 900 of 2400, on a scale up to 255
    details = upload.details
    assert (details.number, details.name, details.sex) == ("MRN-001", "Asha Sample", "female")
    assert (details.age, details.weight_kg, details.scan_date) == (46, 61.5, date(2025, 3, 10))
    assert details.referred_by == "Dr Ravi Example"
    assert details.conditions == "Pacemaker; Headaches since 2023"
    assert details.body_part == "Brain"


def test_missing_details_stay_empty():
    names = (
        "PatientID PatientName PatientSex PatientAge PatientWeight StudyDate BodyPartExamined "
        "ReferringPhysicianName MedicalAlerts AdditionalPatientHistory"
    ).split()
    details = read_upload(make_dicom(**dict.fromkeys(names))).details
    assert not any(details.model_dump().values())


@pytest.mark.parametrize(
    ("fields", "age"),
    [
        ({"PatientAge": "018M"}, 1),
        ({"PatientAge": "010D"}, 0),
        ({"PatientAge": None, "PatientBirthDate": "19800310"}, 45),
        ({"PatientAge": None, "PatientBirthDate": "19800311"}, 44),
        ({"PatientAge": None, "PatientBirthDate": "20300101"}, None),
        ({"PatientAge": "999Y"}, None),
    ],
)
def test_age(fields, age):
    assert read_upload(make_dicom(**fields)).details.age == age


def test_text_from_the_file_is_cleaned():
    details = read_upload(make_dicom(AdditionalPatientHistory="a\r\nb\x07 " + "x" * 900)).details
    assert details.conditions.startswith("Pacemaker; a b x")
    assert len(details.conditions) <= 500


def test_inverted_and_windowed_scans():
    inverted = make_dicom(2400 - make_pixels(), PhotometricInterpretation="MONOCHROME1")
    assert np.array_equal(read_upload(inverted).grey, read_upload(make_dicom()).grey)
    # A window of 0 to 900 makes everything from 900 up white.
    windowed = read_upload(make_dicom(WindowCenter="450", WindowWidth="900")).grey
    assert windowed[40, 70] >= 254 and windowed[0, 0] <= 1
    several = read_upload(make_dicom(WindowCenter=["450", "9"], WindowWidth=["900", "9"])).grey
    assert np.array_equal(several, windowed)


def test_a_picture_survives_the_way_through_dicom():
    """The model must see the same values, whichever format the scan arrives in."""
    picture = (make_pixels() // 10).astype(np.uint8)
    buffer = io.BytesIO()
    make_sample(picture, "1", "Asha Sample").save_as(buffer, enforce_file_format=True)
    assert np.array_equal(read_upload(buffer.getvalue()).grey, picture)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"Modality": "CT"}, "not an MRI"),
        ({"BodyPartExamined": "KNEE"}, "This scan shows: knee"),
        ({"NumberOfFrames": 3}, "several slices"),
        ({"PhotometricInterpretation": "RGB"}, "not a greyscale"),
        ({"PixelData": None}, "holds no image"),
        ({"Rows": 60_000, "Columns": 60_000}, "too large"),
        ({"PixelData": b"1234"}, "damaged"),
        ({"syntax": JPEGLSLossless}, "without compression"),
        ({"syntax": DeflatedExplicitVRLittleEndian}, "without compression"),
    ],
)
def test_unusable_files_are_refused(fields, message):
    with pytest.raises(InvalidImageError, match=message):
        read_upload(make_dicom(**fields))


def test_garbage_after_the_dicom_mark_is_refused():
    with pytest.raises(InvalidImageError):
        read_upload(b"\0" * 128 + b"DICM" + b"\xff" * 500)


def test_blank_slice_is_refused():
    with pytest.raises(InvalidImageError, match="does not look like"):
        read_upload(make_dicom(np.zeros((180, 240), dtype=np.uint16)))
