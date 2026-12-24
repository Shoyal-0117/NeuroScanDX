# NeuroScanDX

A web demo that takes one 2D brain MRI slice, predicts the tumor type, outlines the tumor and shows
what the model looked at.

> **This is an academic demo, not a diagnostic tool.** Do not use it for medical decisions, and do not
> upload real patient data.

## How it will work

1. You upload a PNG or JPG slice.
2. A classifier predicts glioma, meningioma, pituitary tumor or no tumor.
3. If it predicts a tumor, a U-Net outlines the tumor region.
4. Grad-CAM shows which areas influenced the prediction.
5. The results page shows the label, confidence, outline and heatmap.

## Status

The project is being rebuilt on `feature/rebuild-v2`. The setup and dataset splits (phases 0 and
1) are done. There are no trained models, API or web pages yet. See the
[progress log](docs/PROGRESS.md), [system design](docs/SYSTEM_DESIGN.md) and
[way of working](docs/WORKFLOW.md).

## Set up on Windows (Git Bash)

You need [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads).

```bash
# 1. Create and activate a virtual environment
py -3.12 -m venv .venv
source .venv/Scripts/activate

# 2. Install PyTorch with NVIDIA GPU support
pip install torch==2.16.0 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu132

# 3. Install everything else
pip install -r requirements-dev.txt

# 4. Clean notebook output automatically on commit (once per machine)
nbstripout --install

# 5. Check the setup
python -m scripts.check_env
pytest
```

Without an NVIDIA GPU, replace `cu132` with `cpu` in step 2.

## Get the data

```bash
python -m scripts.download_data    # about 1.2 GB, no Kaggle login needed
python -m scripts.audit_datasets   # optional: repeat our checks
```

The split lists are already in `data/splits/`. Do not run `make_splits` again unless the team agrees to
change them.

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
