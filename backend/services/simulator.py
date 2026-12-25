"""A pretend MRI machine, to try the receiver without a real one. Its patients are invented."""

from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid
from pynetdicom import AE
from pynetdicom.sop_class import MRImageStorage, Verification

PICTURES = {".jpg", ".jpeg", ".png"}


def find_pictures(folder: Path) -> list[Path]:
    """The pictures for a test scan. Empty if this server has none."""
    if not folder.is_dir():
        return []
    return sorted(path for path in folder.iterdir() if path.suffix.lower() in PICTURES)


def read_picture(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("L"))


def make_dicom(
    grey: np.ndarray,
    number: str,
    name: str,
    referred_by: str = "Dr Example Referrer",
    scan_date: date | None = None,
    age: int = 46,
    sex: str = "F",
    weight_kg: float = 61.5,
    history: str = "Invented patient for a demo",
) -> Dataset:
    given, _, family = name.rpartition(" ")
    dataset = Dataset()
    dataset.SpecificCharacterSet = "ISO_IR 192"  # UTF-8, so names can be in any script
    dataset.SOPClassUID = MRImageStorage
    dataset.SOPInstanceUID = generate_uid()
    dataset.StudyInstanceUID = generate_uid()
    dataset.SeriesInstanceUID = generate_uid()
    dataset.Modality = "MR"
    dataset.BodyPartExamined = "BRAIN"
    dataset.PatientID = number
    dataset.PatientName = f"{family}^{given}"
    dataset.PatientSex = sex
    dataset.PatientAge = f"{age:03}Y"
    dataset.PatientWeight = weight_kg
    dataset.AdditionalPatientHistory = history
    dataset.ReferringPhysicianName = f"{referred_by.removeprefix('Dr ')}^^^Dr"
    dataset.StudyDate = f"{scan_date or date.today():%Y%m%d}"
    dataset.InstanceNumber = 1
    dataset.Rows, dataset.Columns = grey.shape
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    dataset.BitsAllocated = dataset.BitsStored = 8
    dataset.HighBit = 7
    dataset.PixelRepresentation = 0
    # DICOM needs an even number of bytes.
    dataset.PixelData = grey.tobytes() + b"\0" * (grey.size % 2)
    dataset.WindowCenter, dataset.WindowWidth = 128, 256  # show the full range, as in the picture
    dataset.file_meta = FileMetaDataset()
    dataset.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dataset.file_meta.MediaStorageSOPClassUID = MRImageStorage
    dataset.file_meta.MediaStorageSOPInstanceUID = dataset.SOPInstanceUID
    return dataset


def make_scan(pictures: list[np.ndarray], number: str, name: str, **details) -> list[Dataset]:
    """All slices of one scan carry the same study number."""
    study, slices = generate_uid(), []
    for position, picture in enumerate(pictures, start=1):
        dataset = make_dicom(picture, number, name, **details)
        dataset.StudyInstanceUID, dataset.InstanceNumber = study, position
        slices.append(dataset)
    return slices


def send(slices: list[Dataset], receiver_name: str, host: str, port: int) -> list[int]:
    """Return the app's reply code for each slice, or for the connection test. 0 means success."""
    machine = AE(ae_title="TEST_MRI")
    machine.add_requested_context(Verification)
    machine.add_requested_context(MRImageStorage, ExplicitVRLittleEndian)
    connection = machine.associate(host, port, ae_title=receiver_name)
    if not connection.is_established:
        raise ConnectionError(f"No answer from {host}, port {port}.")
    try:
        replies = [connection.send_c_store(one) for one in slices] or [connection.send_c_echo()]
        return [reply.Status if "Status" in reply else -1 for reply in replies]
    finally:
        connection.release()
