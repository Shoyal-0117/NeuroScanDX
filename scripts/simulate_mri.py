"""Play the part of an MRI machine: send pictures to the app as one scan of an invented patient.

First connect a machine on the "My clinic" page, which shows its receiver name. Then for example:

    python -m scripts.simulate_mri scan1.jpg scan2.jpg --to NSDX_K7QM4TXR --name "Asha Sample"
    python -m scripts.simulate_mri --to NSDX_K7QM4TXR     # only test the connection
"""

import argparse
from pathlib import Path

from backend.services.receiver import NOT_ALLOWED
from backend.services.simulator import make_scan, read_picture, send


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pictures", type=Path, nargs="*")
    parser.add_argument("--to", required=True, help="the receiver name from the My clinic page")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=11112)
    parser.add_argument("--number", default="MRN-001")
    parser.add_argument("--name", default="Asha Sample", help="invented, never a real patient")
    options = parser.parse_args()
    pictures = [read_picture(path) for path in options.pictures]
    slices = make_scan(pictures, options.number, options.name)
    try:
        replies = send(slices, options.to, options.host, options.port)
    except ConnectionError as error:
        raise SystemExit(f"{error} Is the API running with DICOM_PORT set?") from None
    if NOT_ALLOWED in replies:
        raise SystemExit(
            f"Refused: no machine has the receiver name {options.to}.\n"
            "Log in as the clinic's manager, open My clinic and add a machine.\n"
            "Its receiver name starts with NSDX_. Copy it exactly."
        )
    failed = sum(reply != 0 for reply in replies)
    what = f"{len(slices)} slices" if slices else "Connection test"
    print(f"{what}: {'accepted' if not failed else f'{failed} refused, codes {set(replies)}'}")
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
