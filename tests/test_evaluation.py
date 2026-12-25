"""The evaluation must measure what it claims, and must protect the test split."""

import json
import sys
from functools import partial

import numpy as np
import pandas as pd
import pytest
import torch
from PIL import Image
from torch import nn

from backend.services.inference import Pipeline
from models.classifier.model import build_model
from models.classifier.model import save_checkpoint as save_classifier
from models.classifier.robust import NO_TUMOR, add_edited_images
from models.evaluation import evaluate as evaluation
from models.evaluation.hide_tumor import grow, other_side, paint_over
from models.evaluation.measures import (
    apply_temperature,
    brier_score,
    dice,
    expected_calibration_error,
    fit_temperature,
    heatmap_on_tumor,
)
from models.evaluation.shortcuts import load_lgg_pairs
from models.segmenter.unet import UNet
from models.segmenter.unet import save_checkpoint as save_segmenter


def test_calibration_error_is_the_gap_between_confidence_and_accuracy():
    # Always 80% sure, but right in only half of the cases.
    probabilities = np.array([[0.8, 0.2]] * 10)
    truth = np.array([0, 1] * 5)

    error, points = expected_calibration_error(probabilities, truth)

    assert error == pytest.approx(0.3)
    assert points == [{"confidence": pytest.approx(0.8), "accuracy": 0.5, "images": 10}]


def test_full_confidence_is_counted_in_the_last_group():
    error, points = expected_calibration_error(np.array([[1.0, 0.0]]), np.array([0]))
    assert error == 0
    assert points[0]["images"] == 1


def test_brier_score_limits():
    sure = np.array([[1.0, 0.0]])
    assert brier_score(sure, np.array([0])) == 0
    assert brier_score(sure, np.array([1])) == 2


def test_temperature_softens_an_overconfident_model_without_changing_answers():
    probabilities = np.array([[0.99, 0.01]] * 10)
    truth = np.array([0] * 7 + [1] * 3)

    temperature = fit_temperature(probabilities, truth)
    softer = apply_temperature(probabilities, temperature)

    assert temperature > 1
    assert softer[0, 0] == pytest.approx(0.7, abs=0.01)
    assert (softer.argmax(axis=1) == probabilities.argmax(axis=1)).all()


def test_dice_on_empty_and_partial_masks():
    empty, full = np.zeros((4, 4), bool), np.ones((4, 4), bool)
    half = full.copy()
    half[:2] = False
    assert dice(empty, empty) == 1
    assert dice(empty, full) == 0
    assert dice(half, full) == pytest.approx(2 / 3)


def test_heatmap_agreement():
    tumor = np.zeros((10, 10), bool)
    tumor[:5, :2] = True  # a tenth of the image
    everywhere = np.ones((10, 10))
    on_tumor = tumor.astype(float)

    assert heatmap_on_tumor(everywhere, tumor)["focus"] == pytest.approx(1)
    assert heatmap_on_tumor(on_tumor, tumor) == {
        "peak_inside": True,
        "heat_inside": 1.0,
        "focus": pytest.approx(10),
    }
    assert heatmap_on_tumor(np.zeros((10, 10)), tumor)["peak_inside"] is False


@pytest.fixture
def head_with_tumor():
    image = torch.zeros(1, 1, 64, 64, dtype=torch.uint8)
    image[:, :, 8:56, 8:56] = 100
    mask = torch.zeros_like(image)
    mask[:, :, 25:35, 14:24] = 1
    image[mask == 1] = 250
    return image, mask


def test_painting_over_removes_the_tumor_and_nothing_else(head_with_tumor):
    image, mask = head_with_tumor
    hole = grow(mask, 2)
    painted = paint_over(image, hole)

    assert painted[mask == 1].float().sub(100).abs().max() <= 1
    assert torch.equal(painted[hole == 0], image[hole == 0])


def test_control_hole_must_miss_the_tumor(head_with_tumor):
    image, mask = head_with_tumor
    moved, usable = other_side(image, mask)
    assert usable.tolist() == [True]
    assert (moved * mask).sum() == 0

    central = torch.zeros_like(mask)
    central[:, :, 25:35, 27:37] = 1
    assert other_side(image, central)[1].tolist() == [False]


def test_edited_images_get_the_right_labels(head_with_tumor):
    image, mask = head_with_tumor
    images = image.repeat(12, 1, 1, 1)
    masks = mask.repeat(12, 1, 1, 1)
    labels = torch.tensor([0] * 6 + [NO_TUMOR] * 6)
    masks[6:] = 0
    images[6:] = images[6:].clamp(max=100)

    all_images, all_labels = add_edited_images(images, masks, labels)

    assert torch.equal(all_images[:12], images)
    # 2 hidden tumors, 2 tumors with another area painted, 2 painted healthy images.
    assert all_labels[12:].tolist() == [NO_TUMOR] * 2 + [0] * 2 + [NO_TUMOR] * 2
    assert all_images[12:14].max() < 200
    assert all_images[14:16].max() == 250


class BrightnessClassifier(nn.Module):
    """Says glioma if anything is very bright, otherwise no tumor."""

    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(nn.MaxPool2d(32), nn.Conv2d(3, 1, 1))
        self.features[1].weight.data[:] = torch.tensor([1.0, 0, 0]).view(1, 3, 1, 1)
        self.features[1].bias.data[:] = 0
        self.avgpool = nn.AdaptiveMaxPool2d(1)
        self.classifier = nn.Linear(1, 4)
        self.classifier.weight.data = torch.tensor([[5.0], [0.0], [0.0], [0.0]])
        self.classifier.bias.data = torch.tensor([-7.5, -9.0, 0.0, -9.0])


class BrightnessSegmenter(nn.Module):
    def forward(self, x):
        return (x[:, :1] - 1.5) * 20


def test_missed_tumors_count_as_an_empty_outline(tmp_path):
    def save(name, pixels):
        Image.fromarray(pixels).save(tmp_path / name)

    healthy = np.zeros((64, 64), np.uint8)
    healthy[8:56, 8:56] = 60
    tumor = np.zeros_like(healthy)
    tumor[20:36, 20:36] = 255
    save("healthy.png", healthy)
    save("bright.png", np.where(tumor > 0, 255, healthy).astype(np.uint8))
    save("faint.png", np.where(tumor > 0, 70, healthy).astype(np.uint8))
    save("mask.png", tumor)
    rows = [
        ("healthy", "healthy.png", "", "notumor", "axial"),
        ("bright", "bright.png", "mask.png", "glioma", "axial"),
        ("faint", "faint.png", "mask.png", "glioma", "coronal"),
    ]
    columns = ["image_id", "image", "mask", "label", "plane"]
    pd.DataFrame(rows, columns=columns).to_csv(tmp_path / "brisc_val.csv", index=False)

    pipeline = Pipeline(BrightnessClassifier(), BrightnessSegmenter())
    summary, table = evaluation.evaluate(pipeline, "val", 1.0, tmp_path, tmp_path)

    assert table["predicted"].tolist() == ["notumor", "glioma", "notumor"]
    assert table["dice_full_system"].iloc[1] > 0.9
    assert table["dice_full_system"].iloc[2] == 0
    assert summary["error_propagation"]["tumors_called_no_tumor"] == 1
    assert summary["error_propagation"]["healthy_called_tumor"] == 0
    assert summary["heatmap"]["correct_predictions"]["images"] == 1
    assert summary["heatmap"]["wrong_predictions"]["images"] == 1


def test_test_split_is_locked(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(evaluation, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["evaluate", "--split", "test"])
    with pytest.raises(SystemExit):
        evaluation.main()
    assert "used once" in capsys.readouterr().err

    (tmp_path / "system_test.json").write_text("{}")
    monkeypatch.setattr(sys, "argv", ["evaluate", "--split", "test", "--final-test"])
    with pytest.raises(SystemExit):
        evaluation.main()
    assert "already run" in capsys.readouterr().err


def test_lgg_pairs_use_the_folders_made_by_the_download_script(tmp_path):
    patient = tmp_path / "TCGA_XX_0001_20000101"
    patient.mkdir()
    (tmp_path / "data.csv").write_text("not a patient")
    for number in range(1, 9):
        scan = np.zeros((64, 64, 3), np.uint8)
        scan[8:56, 8:56] = (40, 80, 160)  # before contrast, FLAIR, after contrast
        if number == 4:
            scan[..., 2] = scan[..., 1]  # no scan after contrast
        mask = np.zeros((64, 64), np.uint8)
        if number >= 5:
            mask[20:30, 20:30] = 255
        name = f"{patient.name}_{number}"
        Image.fromarray(scan).save(patient / f"{name}.tif")
        Image.fromarray(mask).save(patient / f"{name}_mask.tif")

    pairs = load_lgg_pairs(tmp_path)

    # Slices 3 to 6 are the middle half. Slice 4 has no scan after contrast.
    assert {has_tumor: len(before) for has_tumor, (before, _) in pairs.items()} == {
        False: 1,
        True: 2,
    }
    before, after = pairs[True]
    assert before.max() == 40 and after.max() == 160


def test_full_command_writes_one_report(monkeypatch, tmp_path):
    """Run the real command on two images, so the one-time final test cannot fail on a detail."""
    scan = np.zeros((64, 64), np.uint8)
    scan[8:56, 8:56] = 90
    Image.fromarray(scan).save(tmp_path / "scan.png")
    Image.fromarray(np.where(scan > 0, 255, 0).astype(np.uint8)).save(tmp_path / "mask.png")
    rows = [
        ("a", "scan.png", "mask.png", "glioma", "axial"),
        ("b", "scan.png", "", "notumor", "axial"),
    ]
    table = pd.DataFrame(rows, columns=["image_id", "image", "mask", "label", "plane"])
    table.to_csv(tmp_path / "brisc_test.csv", index=False)
    (tmp_path / "system_val.json").write_text(
        '{"calibration_with_temperature": {"temperature": 1.5}}'
    )
    save_classifier(tmp_path / "c.pt", build_model("resnet18", pretrained=False), "resnet18")
    save_segmenter(tmp_path / "s.pt", UNet((4, 8)), (4, 8))
    for name, value in {
        "RESULTS_DIR": tmp_path,
        "DETAILS_DIR": tmp_path / "details",
        "CLASSIFIER": tmp_path / "c.pt",
        "FIRST_CLASSIFIER": tmp_path / "c.pt",
        "SEGMENTER": tmp_path / "s.pt",
        "evaluate": partial(evaluation.evaluate, split_dir=tmp_path, raw_dir=tmp_path),
        "load_split": partial(evaluation.load_split, split_dir=tmp_path, raw_dir=tmp_path),
    }.items():
        monkeypatch.setattr(evaluation, name, value)
    monkeypatch.setattr(sys, "argv", ["evaluate", "--split", "test", "--final-test"])

    evaluation.main()

    report = json.loads((tmp_path / "system_test.json").read_text())
    assert report["split"] == "test" and report["images"] == 2
    assert report["calibration_with_temperature"]["temperature"] == 1.5
    # Both are the same model here, so both parts of the report must agree.
    assert report["first_classifier_for_comparison"] == report["classification"]
