"""Train the classifier so that it must look at the tumor, not at the kind of scan.

Run from the project root:  python -m models.classifier.robust

BRISC's tumor and no-tumor images look different even outside the tumor. We add edited training
images that break this link:
- tumor painted over, labelled "no tumor", so the kind of scan alone no longer decides the answer
- another area painted over, label kept, so the painting itself does not decide the answer

Results stay apart from the main runs, in runs/classifier_robust/. The test set is never loaded.
Using this model instead of the main one is a separate decision.
"""

import json
import shutil
from statistics import mean, stdev

import torch

from backend.services.preprocessing import CLASSIFIER_SIZE
from models.classifier.compare import SEEDS, get_result
from models.classifier.model import CLASS_NAMES
from models.classifier.train import Config
from models.common import ROOT
from models.evaluation.hide_tumor import grow, other_side, paint_over
from models.segmenter.data import load_split

ARCH = "efficientnet_b0"  # the winner on validation macro-F1
RUNS_DIR = ROOT / "runs" / "classifier_robust"
BEST_MODEL = ROOT / "models" / "classifier" / "weights" / "best_model_robust.pt"
REPORT = ROOT / "docs" / "results" / "classifier_robust_validation.json"
NO_TUMOR = CLASS_NAMES.index("notumor")
SHARE = 1 / 3  # of the images, for each kind of edit


def add_edited_images(
    images: torch.Tensor, masks: torch.Tensor, labels: torch.Tensor, seed: int = 0
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return the original images followed by the edited copies, with their labels."""
    generator = torch.Generator().manual_seed(seed)

    def pick(candidates: torch.Tensor) -> torch.Tensor:
        order = torch.randperm(len(candidates), generator=generator)
        return candidates[order[: round(len(candidates) * SHARE)]]

    holes = grow(masks)
    tumor = (labels != NO_TUMOR).nonzero().flatten()
    healthy = (labels == NO_TUMOR).nonzero().flatten()

    hidden = pick(tumor)
    kept = pick(tumor)
    moved, usable = other_side(images[kept], holes[kept])
    kept, moved = kept[usable], moved[usable]
    # Healthy images get the hole of a random tumor image.
    painted = pick(healthy)
    borrowed = holes[tumor[torch.randint(len(tumor), (len(painted),), generator=generator)]]

    all_images = [
        images,
        paint_over(images[hidden], holes[hidden]),
        paint_over(images[kept], moved),
        paint_over(images[painted], borrowed),
    ]
    all_labels = [labels, torch.full_like(hidden, NO_TUMOR), labels[kept], labels[painted]]
    return torch.cat(all_images), torch.cat(all_labels)


def main() -> None:
    images, masks, table = load_split("train", size=CLASSIFIER_SIZE)
    labels = torch.tensor([CLASS_NAMES.index(name) for name in table["label"]])
    data = add_edited_images(images, masks, labels)
    counts = torch.bincount(data[1], minlength=len(CLASS_NAMES)).tolist()
    print(f"{len(images)} original and {len(data[0]) - len(images)} edited images, {counts=}")

    results = [get_result(Config(arch=ARCH, seed=seed), RUNS_DIR, data) for seed in SEEDS]
    scores = [result["val_macro_f1"] for result in results]
    best = max(results, key=lambda result: result["val_macro_f1"])
    shutil.copyfile(RUNS_DIR / f"{ARCH}_seed{best['seed']}" / "best.pt", BEST_MODEL)
    summary = {
        "note": "Validation scores on unedited images. The test set was not used.",
        "arch": ARCH,
        "training_images_per_class": dict(zip(CLASS_NAMES, counts, strict=True)),
        "mean_val_macro_f1": mean(scores),
        "std_val_macro_f1": stdev(scores),
        "best_seed": best["seed"],
        "runs": results,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"val macro-F1 {mean(scores):.4f} +/- {stdev(scores):.4f}, saved to {BEST_MODEL}")


if __name__ == "__main__":
    main()
