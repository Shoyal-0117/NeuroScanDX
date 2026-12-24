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

**Problems:** not yet run on the Windows laptop with the RTX 4060.

**Next:** system design and the phase 1 plan.

## Design and phase 1 planning (25 Dec 2026)

**Built:** [system design](SYSTEM_DESIGN.md), [way of working](WORKFLOW.md) and a first look at BRISC.

**Why:** one person is building this on more than one computer, so the design and next steps must be
readable without the chat.

**Results:** BRISC downloads without a Kaggle login. The first look found 109 test images with a
near-identical training image. Details are in [DATASETS.md](DATASETS.md).

**Problems:** BRISC's own test set is not cleanly separated from its training set.

**Next:** approve the phase 1 plan, then audit, deduplicate and write the split files.
