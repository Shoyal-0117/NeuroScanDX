"""Play the part of an MRI machine: send pictures to the app as one scan of an invented patient.

First connect a machine on the "My clinic" page, which shows its receiver name. Then for example:

    python -m scripts.simulate_mri scan1.jpg scan2.jpg --to NSDX_K7QM4TXR --name "Asha Sample"
    python -m scripts.simulate_mri --to NSDX_K7QM4TXR     # only test the connection
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from pydicom.dataset import Dataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid
from pynetdicom import AE
from pynetdicom.sop_class import MRImageStorage, Verification

from scripts.make_sample_dicom import make_dicom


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pictures", type=Path, nargs="*")
    parser.add_argument("--to", required=True, help="the receiver name from the My clinic page")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=11112)
    parser.add_argument("--number", default="MRN-001")
    parser.add_argument("--name", default="Asha Sample", help="invented, never a real patient")
    options = parser.parse_args()
    pictures = [np.asarray(Image.open(path).convert("L")) for path in options.pictures]
    slices = make_scan(pictures, options.number, options.name)
    replies = send(slices, options.to, options.host, options.port)
    failed = sum(reply != 0 for reply in replies)
    what = f"{len(slices)} slices" if slices else "Connection test"
    print(f"{what}: {'accepted' if not failed else f'{failed} refused, codes {set(replies)}'}")
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
