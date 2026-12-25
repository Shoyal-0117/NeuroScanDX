"""Does the classifier look at the tumor, or only at the kind of scan?

Run from the project root:  python -m models.evaluation.shortcuts [--classifier PATH]

BRISC's no-tumor images mostly come from other sources than its tumor images, and most of them were
made without contrast agent. A model can then score very well without looking at any tumor. Three
tests, none of which uses the test split:

1. Brightness only: a simple model sees only how many pixels have each grey level, tumor excluded.
2. Hidden tumor: the tumor is painted over. A model that looks at tumors should now say "no tumor".
3. Contrast: the same slices from the LGG dataset, before and after contrast agent.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, f1_score

from backend.services.preprocessing import CLASSIFIER_SIZE, to_model_square
from models.classifier.compare import BEST_MODEL
from models.classifier.model import CLASS_NAMES, load_checkpoint
from models.classifier.train import predict
from models.common import RAW_DIR, ROOT
from models.evaluation.hide_tumor import grow, other_side, paint_over
from models.segmenter.data import load_split

REPORT = ROOT / "docs" / "results" / "shortcuts.json"
NO_TUMOR = CLASS_NAMES.index("notumor")
LGG_SLICES = 300


def brightness_features(images: torch.Tensor, hidden: torch.Tensor) -> np.ndarray:
    """The share of head pixels in each of 32 grey levels. Tumor pixels are left out."""
    rows = []
    for image, hole in zip(images, hidden, strict=True):
        pixels = image[(hole == 0) & (image > 15)].float()
        rows.append(torch.histc(pixels, 32, 0, 255) / max(len(pixels), 1))
    return torch.stack(rows).numpy()


def brightness_only(train: tuple, val: tuple) -> dict:
    features, labels = zip(
        *((brightness_features(images, holes), labels) for images, holes, labels in (train, val)),
        strict=True,
    )
    tumor = [part != NO_TUMOR for part in labels]
    model = RandomForestClassifier(300, random_state=42, class_weight="balanced", n_jobs=-1)
    two_way = model.fit(features[0], tumor[0]).predict(features[1])
    four_way = model.fit(features[0], labels[0]).predict(features[1])
    return {
        "tumor_or_not_balanced_accuracy": float(balanced_accuracy_score(tumor[1], two_way)),
        "chance_balanced_accuracy": 0.5,
        "four_class_macro_f1": float(f1_score(labels[1], four_way, average="macro")),
    }


def says_tumor(model: torch.nn.Module, images: torch.Tensor, device: torch.device) -> torch.Tensor:
    return predict(model, images, device).argmax(dim=1) != NO_TUMOR


def hidden_tumor_test(
    model: torch.nn.Module, images: torch.Tensor, masks: torch.Tensor, device: torch.device
) -> dict:
    """`images` and `masks` hold tumor images only."""
    holes = grow(masks)
    before = says_tumor(model, images, device)
    images, holes = images[before], holes[before]
    after = says_tumor(model, paint_over(images, holes), device)
    moved, usable = other_side(images, holes)
    control = says_tumor(model, paint_over(images[usable], moved[usable]), device)
    return {
        "images_called_tumor": len(images),
        "still_called_tumor_when_hidden": float(after.float().mean()),
        "control_images": int(usable.sum()),
        "still_called_tumor_in_control": float(control.float().mean()),
    }


def load_lgg_pairs(folder: Path) -> dict[bool, tuple[torch.Tensor, torch.Tensor]]:
    """Return (before contrast, after contrast) images, for slices with and without a tumor.

    Each file stores three scans of one slice: before contrast, FLAIR, after contrast.
    """
    slices: dict[bool, list[np.ndarray]] = {True: [], False: []}
    for patient in sorted(path for path in folder.iterdir() if path.is_dir()):
        masks = sorted(patient.glob("*_mask.tif"), key=lambda path: int(path.stem.split("_")[-2]))
        # The first and last slices hold little brain.
        for path in masks[len(masks) // 4 : 3 * len(masks) // 4]:
            with Image.open(path.with_name(path.name.replace("_mask", ""))) as file:
                scan = np.asarray(file.convert("RGB"))
            with Image.open(path) as file:
                has_tumor = bool(np.asarray(file.convert("L")).max() > 127)
            missing = any(np.array_equal(scan[..., 1], scan[..., i]) for i in (0, 2))
            if not missing:  # a missing scan was replaced by a copy of the FLAIR scan
                slices[has_tumor].append(scan)
    random = np.random.default_rng(42)
    pairs = {}
    for has_tumor, scans in slices.items():
        chosen = random.permutation(len(scans))[:LGG_SLICES]
        pairs[has_tumor] = tuple(
            torch.stack(
                [to_model_square(scans[i][..., channel].copy(), CLASSIFIER_SIZE) for i in chosen]
            )
            for channel in (0, 2)
        )
    return pairs


def contrast_test(model: torch.nn.Module, folder: Path, device: torch.device) -> dict:
    report = {}
    for has_tumor, (before, after) in load_lgg_pairs(folder).items():
        report["slices_with_tumor" if has_tumor else "slices_without_tumor"] = {
            "images": len(before),
            "called_tumor_before_contrast": float(says_tumor(model, before, device).float().mean()),
            "called_tumor_after_contrast": float(says_tumor(model, after, device).float().mean()),
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--classifier", type=Path, default=BEST_MODEL)
    parser.add_argument("--report", type=Path, default=REPORT)
    arguments = parser.parse_args()

    parts = []
    for split in ("train", "val"):
        images, masks, table = load_split(split, size=CLASSIFIER_SIZE)
        labels = np.array([CLASS_NAMES.index(name) for name in table["label"]])
        parts.append((images, grow(masks), labels))
    report = {}

    def add(name: str, result: dict) -> None:
        """Print and save after each test, so a later error cannot lose earlier results."""
        report[name] = result
        print(json.dumps({name: result}, indent=2), flush=True)
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(report, indent=2) + "\n"
        arguments.report.write_text(text, encoding="utf-8", newline="\n")

    add("brightness_only", brightness_only(*parts))
    if not arguments.classifier.is_file():
        print(f"No classifier at {arguments.classifier}, so only the first test ran.")
        return
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = load_checkpoint(arguments.classifier, device)[0]
    tumor = torch.from_numpy(labels != NO_TUMOR)
    add("hidden_tumor", hidden_tumor_test(model, images[tumor], masks[tumor], device))
    add("contrast", contrast_test(model, RAW_DIR / "lgg", device))


if __name__ == "__main__":
    main()
