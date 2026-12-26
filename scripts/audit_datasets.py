"""Check every downloaded image and measure how much the datasets repeat themselves.

Run from the project root:  python -m scripts.audit_datasets
Writes docs/dataset_audit.json.
"""

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import imagehash
import numpy as np
import pandas as pd
from PIL import Image

from scripts.datasets import RAW_DIR, ROOT, list_brisc, list_lgg, list_nickparvar
from scripts.duplicates import SAME_IMAGE, SAME_PATIENT, fingerprint_all, similarity

REPORT = ROOT / "docs" / "dataset_audit.json"
PHASH_LIMIT = 4  # of 64 bits


def inspect_image(path: Path) -> dict:
    """Fully decode one image. `Image.verify()` would miss damaged pixel data."""
    try:
        with Image.open(path) as image:
            image.load()
            return {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "phash": imagehash.phash(image).hash.ravel(),
                "size": f"{image.width}x{image.height}",
                "mode": image.mode,
            }
    except (OSError, SyntaxError) as error:
        return {"error": f"{path.name}: {error}"}


def inspect_mask(path: Path) -> dict:
    with Image.open(path) as image:
        mask = np.asarray(image.convert("L"))
    return {
        "tumor_share": float((mask > 127).mean()),
        "only_black_and_white": bool(np.isin(mask, (0, 255)).all()),
    }


def run_parallel(function, paths: list[Path]) -> pd.DataFrame:
    with ProcessPoolExecutor() as pool:
        return pd.DataFrame(list(pool.map(function, paths, chunksize=64)))


def basic_facts(info: pd.DataFrame) -> dict:
    errors = info["error"].dropna().tolist() if "error" in info else []
    return {
        "images": len(info),
        "unreadable": errors,
        "different_sizes": int(info["size"].nunique()),
        "modes": info["mode"].value_counts().to_dict(),
        "byte_identical_extra_copies": int(info["sha256"].dropna().duplicated().sum()),
    }


def mask_facts(masks: pd.DataFrame) -> dict:
    return {
        "masks": len(masks),
        "empty": int((masks["tumor_share"] == 0).sum()),
        "tumor_under_1_percent": int(masks["tumor_share"].between(0, 0.01, "neither").sum()),
        "with_grey_values": int((~masks["only_black_and_white"]).sum()),
    }


def count_matches(scores: np.ndarray) -> dict:
    """Count rows that have at least one match among the columns."""
    best = scores.max(axis=1)
    return {
        "same_image": int((best >= SAME_IMAGE).sum()),
        "same_image_or_likely_same_patient": int((best >= SAME_PATIENT).sum()),
    }


def test_images_seen_in_training(
    table: pd.DataFrame, info: pd.DataFrame, prints: np.ndarray
) -> dict:
    """Compare three ways of finding test images that also appear in training."""
    test = (table["split"] == "test").to_numpy()
    bits = np.stack(info["phash"]).astype(np.float32) * 2 - 1
    distance = (64 - bits[test] @ bits[~test].T) / 2
    return {
        "test_images": int(test.sum()),
        "byte_identical": int(info["sha256"][test].isin(info["sha256"][~test]).sum()),
        "perceptual_hash": int((distance <= PHASH_LIMIT).any(axis=1).sum()),
        "correlation": count_matches(similarity(prints[test], prints[~test])),
    }


def main() -> None:
    brisc, nickparvar, lgg = list_brisc(), list_nickparvar(), list_lgg()
    if min(len(brisc), len(nickparvar), len(lgg)) == 0:
        raise SystemExit("A dataset is missing. Run: python -m scripts.download_data")

    report = {}
    prints = {}
    for name, table in (("brisc2025", brisc), ("nickparvar", nickparvar)):
        paths = [RAW_DIR / path for path in table["image"]]
        info = run_parallel(inspect_image, paths)
        facts = basic_facts(info)
        if facts["unreadable"]:
            raise SystemExit(f"Unreadable files in {name}: {facts['unreadable']}")
        prints[name] = fingerprint_all(paths)
        report[name] = {
            **facts,
            "images_per_class": {
                split: rows["label"].value_counts().sort_index().to_dict()
                for split, rows in table.groupby("split")
            },
            "test_images_seen_in_training": test_images_seen_in_training(table, info, prints[name]),
        }
        if name == "brisc2025":
            standard = (info["size"] == "512x512").groupby(table["label"]).mean()
            report[name]["share_512x512_per_class"] = standard.round(3).to_dict()

    masks = run_parallel(inspect_mask, [RAW_DIR / path for path in brisc["mask"] if path])
    report["brisc2025"]["masks"] = mask_facts(masks)
    report["brisc2025"]["images_also_in_nickparvar"] = count_matches(
        similarity(prints["brisc2025"], prints["nickparvar"])
    )

    info = run_parallel(inspect_image, [RAW_DIR / path for path in lgg["image"]])
    masks = run_parallel(inspect_mask, [RAW_DIR / path for path in lgg["mask"] if path])
    report["lgg"] = {
        **basic_facts(info),
        "patients": int(lgg["patient"].nunique()),
        "images_without_mask_file": int((lgg["mask"] == "").sum()),
        "masks": mask_facts(masks),
    }

    text = json.dumps(report, indent=2)
    REPORT.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
