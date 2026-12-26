# NeuroScanDX

A web demo that takes one 2D brain MRI slice, predicts the tumor type, outlines the tumor and shows
what the model looked at.

> **This is an academic demo, not a diagnostic tool.** Do not use it for medical decisions, and do not
> upload real patient data.

## How it works

1. You upload a DICOM, PNG or JPEG slice.
2. A classifier predicts glioma, meningioma, pituitary tumor or no tumor.
3. If it predicts a tumor, a U-Net outlines the tumor region.
4. Grad-CAM shows which areas influenced the prediction.
5. The results page shows the label, confidence, outline and heatmap.

## Status

The project is being rebuilt on `feature/rebuild-v2`. The models, API, accounts, web pages and Docker
files are built, and the final test is done. See the
[progress log](docs/PROGRESS.md), [system design](docs/SYSTEM_DESIGN.md) and
[way of working](docs/WORKFLOW.md).

## Results

One final run on BRISC's 1,000 test images, after removing every similar image from training:

| Measure | Result |
|---|---|
| Classification macro-F1 | 0.949 (95% interval 0.935 to 0.962) |
| Tumors called "no tumor" | 16 of 860 |
| Healthy scans called tumor | 0 of 140 |
| Mean outline Dice on tumor images, full system | 0.785 |

**Known limits:** meningioma is missed most often and glioma outlines are the weakest. Contrast agent can
sway the classifier, so it may fail on scans from other sources. The heatmap does not show where the tumor
is. Details are in the [progress log](docs/PROGRESS.md).

## Set up on Windows (Git Bash)

1. Install [Git](https://git-scm.com/downloads) and Python 3.12. If `py --version` works, run
   `py install 3.12`. Otherwise use the [Python website](https://www.python.org/downloads/).
2. In the project folder, run the setup script. It installs everything inside `.venv`, stops at the
   first error, and ends by checking the setup and running the tests.

```bash
bash scripts/setup_windows.sh        # add "cpu" at the end if you have no NVIDIA GPU
```

3. In every new terminal, activate the environment before using `python` or `pip`:

```bash
source .venv/Scripts/activate
```

## Get the data

```bash
python -m scripts.download_data    # about 1.2 GB, no Kaggle login needed
python -m scripts.audit_datasets   # optional: repeat our checks
```

The split lists are already in `data/splits/`. Do not run `make_splits` again unless the team agrees to
change them.

## Train

Training needs an NVIDIA GPU to be practical. Finished runs are skipped if you repeat a command.

```bash
python -m models.classifier.compare     # ResNet18 against EfficientNet-B0, about 25 to 50 minutes
python -m models.segmenter.train        # U-Net
python -m models.classifier.robust      # improved classifier that relies more on the tumor
python -m models.evaluation.evaluate    # whole system on the validation images
python -m models.evaluation.shortcuts   # does the classifier look at the tumor?
```

## Run the app

On Windows, `start_demo.bat` starts everything. The [demo guide](docs/START_DEMO.md) shows what to present.

It needs both weight files: `models/classifier/weights/best_model_robust.pt` and
`models/segmenter/weights/best_unet.pt`. They are not on GitHub.

With Docker, run `docker compose up --build` and open http://localhost:5173. Without Docker, use two
terminals:

```bash
uvicorn backend.main:app                # terminal 1, with .venv active
cd frontend && npm ci && npm run dev    # terminal 2, needs Node.js 24
```

Only approved accounts can analyze a scan. Make the first admin with `python -m scripts.create_admin`, or in
Docker with `docker compose exec api python -m scripts.create_admin`.

To change a setting, copy `.env.example` to `.env`. Run the tests with `pytest`, and with `npm test`
inside `frontend/`.

## Folders

| Folder | What goes in it |
|---|---|
| `data/` | Datasets, never committed. Only the lists in `data/splits/` are |
| `notebooks/` | Data exploration and training notebooks |
| `models/` | Classifier, U-Net segmenter and Grad-CAM code |
| `backend/` | FastAPI app |
| `frontend/` | React app |
| `scripts/` | Command-line helpers |
| `tests/` | Automated tests |
| `docs/` | Datasets, decisions and progress log |

## Git rules

- Never commit to `main`. Work on a branch and merge by Pull Request.
- Never commit datasets, model weights or `.env`.

## Team

**Shoyal Haldar** (project owner, currently building all tracks) and Ayaz Anwar, Inderprastha
Engineering College.
