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

**Next:** approve the open items in [DECISIONS.md](DECISIONS.md), then phase 1 (dataset download and
audit).
