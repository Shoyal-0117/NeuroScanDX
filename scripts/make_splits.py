"""Create the train, validation and test lists for BRISC.

Run from the project root:  python -m scripts.make_splits

- The official 1,000 test images are never changed.
- Similar images form a group. A training image is removed if its group contains a test image.
- Identical training images with different labels are removed, because one label must be wrong.
- Validation is taken from the remaining training images, one whole group at a time.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from scripts.datasets import RAW_DIR, ROOT, list_brisc
from scripts.duplicates import (
    SAME_IMAGE,
    SAME_PATIENT,
    fingerprint_all,
    group_similar,
    similarity,
)

SPLIT_DIR = ROOT / "data" / "splits"
SEED = 42
VALIDATION_FOLDS = 7  # one fold of seven is about 14%
COLUMNS = ["image_id", "image", "mask", "label", "plane", "group"]


def find_label_conflicts(scores: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Mark images that have an identical copy with a different label."""
    different = labels[:, None] != labels[None, :]
    return ((scores >= SAME_IMAGE) & different).any(axis=1)


def assign_splits(images: pd.DataFrame, scores: np.ndarray, seed: int = SEED) -> pd.DataFrame:
    """Return `images` with a group number and its final split or removal reason."""
    result = images.copy()
    result["group"] = group_similar(scores, SAME_PATIENT)

    is_test = (result["split"] == "test").to_numpy()
    test_groups = set(result.loc[is_test, "group"])
    in_test_group = result["group"].isin(test_groups).to_numpy()
    conflict = find_label_conflicts(scores, result["label"].to_numpy())

    result["final"] = "train"
    result.loc[conflict, "final"] = "removed: label conflict"
    result.loc[in_test_group, "final"] = "removed: similar to test"
    result.loc[is_test, "final"] = "test"

    pool = result[result["final"] == "train"]
    folds = StratifiedGroupKFold(n_splits=VALIDATION_FOLDS, shuffle=True, random_state=seed)
    strata = pool["label"] + "_" + pool["plane"]
    _, validation = next(folds.split(pool, strata, pool["group"]))
    result.loc[pool.index[validation], "final"] = "val"
    return result


def save_splits(result: pd.DataFrame, folder: Path) -> dict:
    """Write one CSV per split, the removed images, and a summary."""
    folder.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name in ("train", "val", "test"):
        rows = result[result["final"] == name]
        rows[COLUMNS].to_csv(folder / f"brisc_{name}.csv", index=False, lineterminator="\n")
        counts[name] = {"total": len(rows), **rows["label"].value_counts().sort_index().to_dict()}
    removed = result[result["final"].str.startswith("removed")]
    removed[["image_id", "label", "group", "final"]].to_csv(
        folder / "brisc_removed.csv", index=False, lineterminator="\n"
    )
    summary = {
        "seed": SEED,
        "same_image_threshold": SAME_IMAGE,
        "same_patient_threshold": SAME_PATIENT,
        "counts": counts,
        "removed": removed["final"].value_counts().to_dict(),
    }
    (folder / "brisc_summary.json").write_text(json.dumps(summary, indent=2) + "\n", newline="\n")
    return summary


def main() -> None:
    images = list_brisc()
    if len(images) != 6000:
        raise SystemExit(
            f"Expected 6000 BRISC images in {RAW_DIR}, found {len(images)}. "
            "Run: python -m scripts.download_data"
        )
    prints = fingerprint_all([RAW_DIR / path for path in images["image"]])
    result = assign_splits(images, similarity(prints, prints))
    print(json.dumps(save_splits(result, SPLIT_DIR), indent=2))


if __name__ == "__main__":
    main()
