"""Phase 5: U-Net interface, masks, scores and one tiny training run."""

import json

import numpy as np
import pandas as pd
import pytest
import torch
from PIL import Image

from models.common import save_progress
from models.segmenter.data import augment, load_split
from models.segmenter.metrics import dice_and_iou, dice_bce_loss
from models.segmenter.train import Config, get_result, score, train
from models.segmenter.unet import UNet, load_checkpoint, save_checkpoint

SMALL = (4, 8, 16)


def square_mask(top: int, size: int = 10) -> torch.Tensor:
    mask = torch.zeros(1, 1, 64, 64)
    mask[:, :, top : top + size, 20 : 20 + size] = 1
    return mask


def test_unet_returns_one_logit_per_pixel():
    model = UNet().eval()
    torch.nn.init.constant_(model.output.weight, 0)
    torch.nn.init.constant_(model.output.bias, 5)
    with torch.inference_mode():
        output = model(torch.randn(1, 3, 256, 256))
    assert output.shape == (1, 1, 256, 256)
    # A raw logit can be 5. If the model applied a sigmoid itself, this would be 0.99.
    assert (output == 5).all()


def test_every_layer_learns():
    model = UNet(SMALL)
    dice_bce_loss(model(torch.randn(2, 3, 64, 64)), square_mask(5).repeat(2, 1, 1, 1)).backward()
    assert all(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


def test_checkpoint_gives_the_same_mask(tmp_path):
    model = UNet(SMALL).eval()
    save_checkpoint(tmp_path / "unet.pt", model, SMALL, seed=7)
    loaded, details = load_checkpoint(tmp_path / "unet.pt")
    image = torch.randn(1, 3, 64, 64)

    assert details["seed"] == 7
    with torch.inference_mode():
        assert torch.equal(model(image), loaded(image))


def test_dice_and_iou_values():
    empty = torch.zeros(1, 1, 64, 64)
    cases = [
        (square_mask(10), square_mask(10), 1.0, 1.0),  # perfect
        (square_mask(15), square_mask(10), 0.5, 1 / 3),  # half overlap
        (square_mask(40), square_mask(10), 0.0, 0.0),  # wrong place
        (empty, empty, 1.0, 1.0),  # correctly empty
        (square_mask(10), empty, 0.0, 0.0),  # false tumor
        (empty, square_mask(10), 0.0, 0.0),  # missed tumor
    ]
    for predicted, truth, expected_dice, expected_iou in cases:
        dice, iou = dice_and_iou(predicted, truth)
        assert dice.item() == pytest.approx(expected_dice)
        assert iou.item() == pytest.approx(expected_iou)


def test_summary_separates_tumor_and_healthy_images():
    empty = torch.zeros(1, 1, 64, 64)
    truth = torch.cat([square_mask(10), square_mask(10), empty, empty]).to(torch.uint8)
    predicted = torch.cat([square_mask(10), empty, square_mask(5), empty]).to(torch.uint8)
    table = pd.DataFrame({"label": ["glioma", "pituitary", "notumor", "notumor"]})

    summary, _ = score(predicted, truth, table)

    assert summary["dice_all_images"] == summary["dice_tumor_images"] == 0.5
    assert summary["tumors_missed_completely"] == 1
    assert summary["false_tumor_on_healthy"] == 1
    assert (summary["tumor_images"], summary["healthy_images"]) == (2, 2)
    assert summary["per_class"]["glioma"]["dice"] == 1.0


def test_loss_prefers_the_right_mask():
    truth = square_mask(10)
    right, wrong = truth * 20 - 10, square_mask(40) * 20 - 10
    assert dice_bce_loss(right, truth) < 0.05 < dice_bce_loss(wrong, truth)


def test_image_and_mask_move_together():
    mask = square_mask(20, size=20).repeat(6, 1, 1, 1)
    images = (mask * 200).to(torch.uint8)

    moved, moved_mask = augment(images, mask, torch.Generator().manual_seed(0))

    assert set(moved_mask.unique().tolist()) == {0.0, 1.0}
    dice, _ = dice_and_iou(moved > 85, moved_mask)
    assert dice.min() > 0.93
    assert not torch.equal(moved_mask, mask)


@pytest.fixture
def tiny_data(tmp_path):
    """Dark images with a bright 'tumor' square. Every third image has no tumor and no mask."""
    rng = np.random.default_rng(0)
    (tmp_path / "raw").mkdir()
    for split, count in (("train", 12), ("val", 6)):
        rows = []
        for number in range(count):
            pixels = rng.integers(40, 70, (64, 64), dtype=np.uint8)
            row = {
                "image_id": f"{split}_{number}",
                "image": f"{split}_{number}.png",
                "mask": "",
                "label": "notumor",
                "plane": "axial",
            }
            if number % 3:
                top, left = rng.integers(5, 40, 2)
                mask = np.zeros((64, 64), dtype=np.uint8)
                mask[top : top + 16, left : left + 16] = 255
                pixels[mask > 0] = 230
                row |= {"mask": f"{split}_{number}_mask.png", "label": "glioma"}
                Image.fromarray(mask).save(tmp_path / "raw" / row["mask"])
            Image.fromarray(pixels).save(tmp_path / "raw" / row["image"])
            rows.append(row)
        pd.DataFrame(rows).to_csv(tmp_path / f"brisc_{split}.csv", index=False)
    return tmp_path


def test_healthy_images_get_an_empty_mask(tiny_data):
    images, masks, table = load_split("val", tiny_data, tiny_data / "raw")

    assert images.shape == masks.shape == (6, 1, 256, 256)
    has_mask = masks.flatten(1).any(dim=1).tolist()
    assert has_mask == (table["label"] == "glioma").tolist()


def test_tiny_training_run_learns_and_saves(tiny_data):
    config = Config(batch_size=4, max_epochs=6, widths=SMALL)
    result = train(config, tiny_data / "runs", tiny_data, tiny_data / "raw")
    folder = tiny_data / "runs" / "seed42"

    assert result["history"][-1]["train_loss"] < result["history"][0]["train_loss"]
    assert result["validation"]["tumor_images"] == 4
    assert result["validation"]["healthy_images"] == 2
    assert len(pd.read_csv(folder / "val_scores.csv")) == 6
    assert load_checkpoint(folder / "best.pt")[1]["epoch"] == result["best_epoch"]
    assert json.loads((folder / "result.json").read_text()) == result
    # A finished run with the same settings is reused, not trained again.
    assert get_result(config, tiny_data / "runs") == result


@pytest.mark.parametrize("stop_after", [2, 6])
def test_stopped_run_continues_with_the_same_result(tiny_data, monkeypatch, stop_after):
    config = Config(batch_size=4, max_epochs=6, widths=SMALL)
    whole = train(config, tiny_data / "a", tiny_data, tiny_data / "raw")

    def save_then_stop(path, settings, **state):
        save_progress(path, settings, **state)
        if len(state["history"]) == stop_after:
            raise KeyboardInterrupt

    monkeypatch.setattr("models.segmenter.train.save_progress", save_then_stop)
    with pytest.raises(KeyboardInterrupt):
        train(config, tiny_data / "b", tiny_data, tiny_data / "raw")
    monkeypatch.setattr("models.segmenter.train.save_progress", save_progress)
    torch.rand(5)  # other work must not matter
    continued = train(config, tiny_data / "b", tiny_data, tiny_data / "raw")

    assert continued["history"] == whole["history"]
    assert continued["validation"] == whole["validation"]
    assert not (tiny_data / "b" / "seed42" / "progress.pt").exists()
