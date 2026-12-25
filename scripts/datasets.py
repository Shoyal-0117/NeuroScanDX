"""Find the raw dataset files and list them as tables."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

# Folder name in the dataset -> class name used in this project.
LABELS = {
    "glioma": "glioma",
    "meningioma": "meningioma",
    "no_tumor": "notumor",
    "notumor": "notumor",
    "pituitary": "pituitary",
}


def list_brisc(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """One row per BRISC image. `mask` is empty for images without a tumor."""
    root = raw_dir / "brisc2025"
    planes = {"ax": "axial", "co": "coronal", "sa": "sagittal"}
    rows = []
    for path in sorted((root / "classification_task").glob("*/*/*.jpg")):
        split, folder = path.parts[-3], path.parts[-2]
        mask = root / "segmentation_task" / split / "masks" / f"{path.stem}.png"
        rows.append(
            {
                "image_id": path.stem,
                "image": path.relative_to(raw_dir).as_posix(),
                "mask": mask.relative_to(raw_dir).as_posix() if mask.exists() else "",
                "label": LABELS[folder],
                "plane": planes[path.stem.split("_")[-2]],
                "split": split,
            }
        )
    return pd.DataFrame(rows)


def list_nickparvar(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """One row per Nickparvar image."""
    splits = {"Training": "train", "Testing": "test"}
    rows = [
        {
            "image": path.relative_to(raw_dir).as_posix(),
            "label": LABELS[path.parent.name],
            "split": splits[path.parent.parent.name],
        }
        for path in sorted((raw_dir / "nickparvar").glob("*/*/*.jpg"))
    ]
    return pd.DataFrame(rows)


def list_lgg(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """One row per LGG image. The mask is matched by filename, not by position."""
    rows = []
    for path in sorted((raw_dir / "lgg").glob("*/*.tif")):
        if path.stem.endswith("_mask"):
            continue
        mask = path.with_name(f"{path.stem}_mask.tif")
        rows.append(
            {
                "image": path.relative_to(raw_dir).as_posix(),
                "mask": mask.relative_to(raw_dir).as_posix() if mask.exists() else "",
                "patient": path.parent.name,
            }
        )
    return pd.DataFrame(rows)
