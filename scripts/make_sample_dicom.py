"""Turn a PNG or JPEG slice into a DICOM file with invented patient details, for demos.

Our dataset has only pictures. This gives a file like the ones that an MRI machine writes, without
using a real patient's data. Example:

    python scripts/make_sample_dicom.py scan.jpg sample.dcm --number MRN-001 --name "Asha Sample"
"""

import argparse
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage, generate_uid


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("picture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--number", default="MRN-001")
    parser.add_argument("--name", default="Asha Sample", help="invented, never a real patient")
    parser.add_argument("--referred-by", default="Dr Example Referrer")
    parser.add_argument("--scan-date", type=date.fromisoformat, help="for example 2025-03-10")
    parser.add_argument("--age", type=int, default=46)
    parser.add_argument("--sex", choices=["F", "M", "O"], default="F")
    options = vars(parser.parse_args())
    grey = np.asarray(Image.open(options.pop("picture")).convert("L"))
    output = options.pop("output")
    make_dicom(grey, **options).save_as(output, enforce_file_format=True)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
