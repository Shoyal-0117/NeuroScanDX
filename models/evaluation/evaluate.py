"""Score the complete system on one split, exactly as the app runs it.

Run from the project root:
    python -m models.evaluation.evaluate                                  # validation
    python -m models.evaluation.evaluate --split test --final-test        # once, at the very end

The test split needs the extra flag and refuses to run twice, because repeated looks at the test
set would turn it into a second validation set.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix

from backend.services.inference import NO_TUMOR, Pipeline
from backend.services.preprocessing import decode_image, find_frame
from models.classifier.compare import BEST_MODEL as FIRST_CLASSIFIER
from models.classifier.data import load_split
from models.classifier.model import CLASS_NAMES, load_checkpoint
from models.classifier.robust import BEST_MODEL as CLASSIFIER
from models.classifier.train import predict
from models.common import RAW_DIR, ROOT, SPLIT_DIR
from models.evaluation.measures import (
    apply_temperature,
    brier_score,
    dice,
    expected_calibration_error,
    fit_temperature,
    heatmap_on_tumor,
)
from models.segmenter.train import BEST_MODEL as SEGMENTER

RESULTS_DIR = ROOT / "docs" / "results"
DETAILS_DIR = ROOT / "runs" / "evaluation"
PROBABILITIES = [f"p_{name}" for name in CLASS_NAMES]


def evaluate_image(pipeline: Pipeline, row: dict, raw_dir: Path) -> dict:
    grey = decode_image((raw_dir / row["image"]).read_bytes())
    result = pipeline.run_pipeline(grey)
    found = result.mask if result.mask is not None else np.zeros(grey.shape, dtype=bool)
    values = {
        "image_id": row["image_id"],
        "plane": row["plane"],
        "true": row["label"],
        "predicted": result.label,
        **{f"p_{name}": value for name, value in result.probabilities.items()},
        "outline_drawn": bool(found.any()),
    }
    if row["mask"]:
        with Image.open(raw_dir / row["mask"]) as file:
            tumor = np.asarray(file.convert("L")) > 127
        # The U-Net alone, whatever the classifier said.
        alone = found if result.mask is not None else pipeline.outline_tumor(grey, find_frame(grey))
        values |= {
            "tumor_share": float(tumor.mean()),
            "dice_unet_alone": dice(alone, tumor),
            "dice_full_system": dice(found, tumor),
            **heatmap_on_tumor(result.heatmap, tumor),
        }
    return values


def classification_scores(table: pd.DataFrame) -> dict:
    report = classification_report(
        table["true"],
        table["predicted"],
        labels=CLASS_NAMES,
        output_dict=True,
        zero_division=0,
    )
    keys = ("precision", "recall", "f1-score")
    return {
        "accuracy": float((table["true"] == table["predicted"]).mean()),
        "macro": {key: report["macro avg"][key] for key in keys},
        "per_class": {name: {key: report[name][key] for key in keys} for name in CLASS_NAMES},
        "confusion_matrix": confusion_matrix(
            table["true"], table["predicted"], labels=CLASS_NAMES
        ).tolist(),
    }


def calibration_scores(probabilities: np.ndarray, truth: np.ndarray) -> dict:
    error, points = expected_calibration_error(probabilities, truth)
    return {
        "expected_calibration_error": error,
        "brier_score": brier_score(probabilities, truth),
        "reliability": points,
    }


def heatmap_scores(table: pd.DataFrame) -> dict | None:
    if table.empty:
        return None
    return {
        "images": len(table),
        "peak_inside_tumor": float(table["peak_inside"].astype(float).mean()),
        "mean_heat_inside_tumor": float(table["heat_inside"].mean()),
        "median_focus": float(table["focus"].median()),
    }


def summarise(table: pd.DataFrame, temperature: float) -> dict:
    probabilities = table[PROBABILITIES].to_numpy()
    truth = np.array([CLASS_NAMES.index(name) for name in table["true"]])
    healthy = table[table["true"] == NO_TUMOR]
    tumors = table[table["true"] != NO_TUMOR]
    missed = tumors["predicted"] == NO_TUMOR
    correct = tumors["true"] == tumors["predicted"]
    return {
        "images": len(table),
        "classification": classification_scores(table),
        "macro_f1_by_plane": {
            plane: classification_scores(part)["macro"]["f1-score"]
            for plane, part in table.groupby("plane")
        },
        "calibration": calibration_scores(probabilities, truth),
        "calibration_with_temperature": {
            "temperature": temperature,
            **calibration_scores(apply_temperature(probabilities, temperature), truth),
        },
        "error_propagation": {
            "tumor_images": len(tumors),
            "tumors_called_no_tumor": int(missed.sum()),
            "healthy_images": len(healthy),
            "healthy_called_tumor": int((healthy["predicted"] != NO_TUMOR).sum()),
            "healthy_with_an_outline": int(healthy["outline_drawn"].sum()),
        },
        "segmentation": {
            "mean_dice_unet_alone": float(tumors["dice_unet_alone"].mean()),
            "mean_dice_full_system": float(tumors["dice_full_system"].mean()),
            "median_dice_unet_alone": float(tumors["dice_unet_alone"].median()),
            "tumors_with_zero_dice": int((tumors["dice_unet_alone"] == 0).sum()),
            "dice_by_class": tumors.groupby("true")["dice_unet_alone"].mean().to_dict(),
            "dice_by_plane": tumors.groupby("plane")["dice_unet_alone"].mean().to_dict(),
        },
        "heatmap": {
            "correct_predictions": heatmap_scores(tumors[correct]),
            "wrong_predictions": heatmap_scores(tumors[~correct]),
        },
    }


def evaluate(
    pipeline: Pipeline,
    split: str,
    temperature: float | None = None,
    split_dir: Path = SPLIT_DIR,
    raw_dir: Path = RAW_DIR,
) -> tuple[dict, pd.DataFrame]:
    """Return the summary and one row per image. Without a temperature, one is fitted here."""
    rows = pd.read_csv(split_dir / f"brisc_{split}.csv", keep_default_na=False).to_dict("records")
    table = pd.DataFrame([evaluate_image(pipeline, row, raw_dir) for row in rows])
    if temperature is None:
        truth = np.array([CLASS_NAMES.index(name) for name in table["true"]])
        temperature = fit_temperature(table[PROBABILITIES].to_numpy(), truth)
    return {"split": split, **summarise(table, temperature)}, table


def score_first_classifier(split: str, device: str) -> dict:
    """Score the classifier from before the shortcut fix, only to compare both in the report."""
    images, labels, _ = load_split(split)
    model = load_checkpoint(FIRST_CLASSIFIER, device)[0]
    predicted = predict(model, images, torch.device(device)).argmax(dim=1)
    names = np.array(CLASS_NAMES)
    return classification_scores(
        pd.DataFrame({"true": names[labels.numpy()], "predicted": names[predicted.numpy()]})
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=("val", "test"), default="val")
    parser.add_argument("--final-test", action="store_true", help="needed for the test split")
    arguments = parser.parse_args()

    report = RESULTS_DIR / f"system_{arguments.split}.json"
    temperature = None
    if arguments.split == "test":
        if not arguments.final_test:
            parser.error("The test split is used once, at the very end. Add --final-test to do so.")
        if report.exists():
            parser.error(f"The final test was already run. See {report}.")
        validation = RESULTS_DIR / "system_val.json"
        if not validation.exists():
            parser.error("Evaluate the validation split first. It sets the temperature.")
        saved = json.loads(validation.read_text(encoding="utf-8"))
        temperature = saved["calibration_with_temperature"]["temperature"]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    pipeline = Pipeline.from_files(CLASSIFIER, SEGMENTER, device)
    first = score_first_classifier(arguments.split, device)
    summary, table = evaluate(pipeline, arguments.split, temperature)
    summary["first_classifier_for_comparison"] = first

    DETAILS_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(DETAILS_DIR / f"{arguments.split}_images.csv", index=False)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
