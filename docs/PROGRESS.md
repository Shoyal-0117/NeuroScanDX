# Progress log

## Phase 0: project setup (25 Dec 2026)

**Built:** folder skeleton, pinned Python packages, Git ignore rules, setup check, tests, GitHub
Actions workflow and docs. The old notebook and requirements file were removed on this branch only.
They remain on `main`.

**Why:** a repeatable setup means results can be reproduced, and data or secrets cannot be committed
by accident.

**Commands:** `ruff check .`, `ruff format --check .`, `pytest`, `python -m scripts.check_env`

**Results:** on Linux with Python 3.12.3, lint and format checks were clean and 14 of 14 tests passed.
`check_env` found all 19 pinned packages and warned that there was no GPU, as expected there.

**Problems:** on Shoyal's Windows laptop, Python 3.12 was missing, so no `.venv` was made and the
packages went into Anaconda. The setup is now one script that stops at the first error
(`scripts/setup_windows.sh`).

**Next:** system design and the phase 1 plan.

## Design and phase 1 planning (25 Dec 2026)

**Built:** [system design](SYSTEM_DESIGN.md), [way of working](WORKFLOW.md) and a first look at BRISC.

**Why:** one person is building this on more than one computer, so the design and next steps must be
readable without the chat.

**Results:** BRISC downloads without a Kaggle login. The first look found 109 test images with a
near-identical training image. Phase 1 raised this to 571, because the first look missed mirrored copies.

**Problems:** BRISC's own test set is not cleanly separated from its training set.

**Next:** approve the phase 1 plan, then audit, deduplicate and write the split files.

## Phase 1: dataset audit and splits (25 Dec 2026)

**Built:** download, audit and split scripts, their tests, the split lists in `data/splits/`, and a new
data exploration notebook.

**Why:** if test images also appear in training, a model can score well by memory. The splits must be
fair before any training starts.

**Commands:** `python -m scripts.download_data`, `python -m scripts.audit_datasets`,
`python -m scripts.make_splits`, `pytest`

**Results:** 571 of BRISC's 1,000 test images have a copy in training, mostly mirrored. After cleaning
we have 3,283 training, 548 validation and 1,000 test images, and no similar images shared between
them. All 29 tests passed on Linux.

**Problems:** BRISC has no patient IDs, so some patient overlap can remain. Kaggle limits repeated
downloads, so the script asks you to wait and run it again when that happens.

**Next:** the splits are approved and locked. Phase 2 is shared preprocessing. It should keep each image's
proportions, because image shape differs by class.

## Phase 2: shared preprocessing (25 Dec 2026)

**Built:** `backend/services/preprocessing.py`, its tests, and `scripts/check_preprocessing.py`.

**What it does:** decodes a PNG or JPEG, converts it to greyscale, trims the dark border, pads to a
square, resizes, and normalises. It treats masks the same way and can map model output back onto the
original image.

**Why:** training and the app must see images in exactly the same form. Trimming and padding also stop
the model from using image shape as a clue.

**Commands:** `pytest`, `python -m scripts.check_preprocessing`

**Results:** all 53 tests passed on Linux. On all 3,831 training and validation images:

- No image lost any tumor pixels.
- Masks shrunk to 256×256 and mapped back matched the originals with a mean Dice of 0.982. So
  resizing alone costs only a little accuracy.
- Using shape alone to find "no tumor" scored F1 0.80 before preprocessing and 0.49 after. Always
  answering "no tumor" scores 0.43, so most of that clue is gone.

**Problems:** some shape information remains, because heads differ in shape between views.

**Laptop check:** on Shoyal's Windows laptop (Python 3.12.10, RTX 4060 with 8 GB), all 53 tests passed.
The datasets are downloaded there, and `check_preprocessing` gave the same results as on Linux.

**Next:** phase 3 (classifier training).
