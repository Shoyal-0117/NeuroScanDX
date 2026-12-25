"""Turn a PNG or JPEG slice into a DICOM file with invented patient details, for demos.

Our dataset has only pictures. This gives a file like the ones that an MRI machine writes, without
using a real patient's data. Example:

    python -m scripts.make_sample_dicom scan.jpg sample.dcm --number MRN-001 --name "Asha Sample"
"""

import argparse
from datetime import date
from pathlib import Path

from backend.services.simulator import make_dicom, read_picture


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
    grey = read_picture(options.pop("picture"))
    output = options.pop("output")
    make_dicom(grey, **options).save_as(output, enforce_file_format=True)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
