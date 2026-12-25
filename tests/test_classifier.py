"""Phase 3: model interface, data loading, augmentation and one tiny training run."""

import json

import numpy as np
import pandas as pd
import pytest
import torch
from PIL import Image

from models.classifier.compare import choose_best
from models.classifier.data import augment, load_split
from models.classifier.model import (
    ARCHITECTURES,
    CLASS_NAMES,
    build_model,
    get_head,
    load_checkpoint,
    save_checkpoint,
)
from models.classifier.train import Config, make_optimizer, train, train_one_epoch
from models.common import save_progress


def test_class_order_is_the_locked_one():
    assert CLASS_NAMES == ("glioma", "meningioma", "notumor", "pituitary")


@pytest.mark.parametrize("arch", ARCHITECTURES)
def test_model_returns_four_raw_logits(arch):
    model = build_model(arch, pretrained=False).eval()
    with torch.inference_mode():
        output = model(torch.randn(2, 3, 224, 224))

    assert output.shape == (2, 4)
    # Softmax output would sum to 1. The model must return raw logits.
    assert not torch.allclose(output.sum(dim=1), torch.ones(2), atol=1e-3)


def test_unknown_architecture_is_rejected():
    with pytest.raises(ValueError, match="Unknown architecture"):
        build_model("vgg16")


def test_checkpoint_gives_the_same_predictions(tmp_path):
    model = build_model("resnet18", pretrained=False).eval()
    save_checkpoint(tmp_path / "model.pt", model, "resnet18", seed=1)
    loaded, details = load_checkpoint(tmp_path / "model.pt")
    image = torch.randn(1, 3, 224, 224)

    assert details["seed"] == 1
    with torch.inference_mode():
        assert torch.equal(model(image), loaded(image))


def test_checkpoint_with_another_class_order_is_rejected(tmp_path):
    torch.save({"arch": "resnet18", "class_names": ["a", "b"]}, tmp_path / "model.pt")
    with pytest.raises(ValueError, match="another class order"):
        load_checkpoint(tmp_path / "model.pt")


def test_augmentation_changes_each_image_mildly():
    images = torch.zeros(8, 1, 64, 64, dtype=torch.uint8)
    images[:, :, 20:44, 16:40] = 200

    first = augment(images, torch.Generator().manual_seed(0))
    second = augment(images, torch.Generator().manual_seed(0))

    assert first.shape == images.shape
    assert torch.equal(first, second)
    assert first.min() >= 0 and first.max() <= 255
    assert not torch.allclose(first[0], first[1])
    # The bright square keeps roughly its size, so nothing important is lost.
    area = (first > 100).float().mean(dim=(1, 2, 3)) / (24 * 24 / 64**2)
    assert ((area > 0.7) & (area < 1.35)).all()


@pytest.fixture
def tiny_data(tmp_path):
    """Images where each class has its bright square in a different corner."""
    corners = {"glioma": (8, 8), "meningioma": (8, 40), "notumor": (40, 8), "pituitary": (40, 40)}
    rng = np.random.default_rng(0)
    (tmp_path / "raw").mkdir()
    for split, per_class in (("train", 6), ("val", 2)):
        rows = []
        for label, (top, left) in corners.items():
            for number in range(per_class):
                pixels = rng.integers(40, 70, (64, 64), dtype=np.uint8)
                pixels[top : top + 16, left : left + 16] = 230
                name = f"{split}_{label}_{number}"
                Image.fromarray(pixels).save(tmp_path / "raw" / f"{name}.png")
                rows.append({"image_id": name, "image": f"{name}.png", "label": label})
        pd.DataFrame(rows).to_csv(tmp_path / f"brisc_{split}.csv", index=False)
    return tmp_path


def test_split_is_loaded_with_matching_labels(tiny_data):
    images, labels, ids = load_split("val", tiny_data, tiny_data / "raw")

    assert images.shape == (8, 1, 224, 224)
    assert images.dtype == torch.uint8
    assert [CLASS_NAMES[i] for i in labels] == [name.split("_")[1] for name in ids]


@pytest.mark.parametrize("arch", ARCHITECTURES)
def test_first_stage_changes_only_the_new_head(arch):
    model = build_model(arch, pretrained=False)
    config = Config(arch=arch, batch_size=4)
    optimizer = make_optimizer(model, config, head_only=True)
    head_keys = {id(value) for value in get_head(model).state_dict(keep_vars=True).values()}
    before = {key: value.clone() for key, value in model.state_dict().items()}

    images = torch.randint(0, 255, (4, 1, 224, 224), dtype=torch.uint8)
    generator = torch.Generator().manual_seed(0)
    train_one_epoch(model, images, torch.arange(4), optimizer, config, generator, head_only=True)

    for key, value in model.state_dict(keep_vars=True).items():
        assert torch.equal(value, before[key]) == (id(value) not in head_keys), key


def test_tiny_training_run_saves_everything_and_repeats(tiny_data):
    config = Config(batch_size=8, head_epochs=1, max_epochs=3, fine_tune_lr=1e-3, pretrained=False)
    first = train(config, tiny_data / "a", tiny_data, tiny_data / "raw")
    second = train(config, tiny_data / "b", tiny_data, tiny_data / "raw")
    folder = tiny_data / "a" / "resnet18_seed42"

    history = pd.read_csv(folder / "history.csv")
    assert history["stage"].tolist() == ["head", "fine-tune", "fine-tune"]
    assert first["val_macro_f1"] == history["val_macro_f1"].max()
    assert np.sum(first["validation"]["confusion_matrix"]) == 8
    assert len(pd.read_csv(folder / "val_predictions.csv")) == 8
    assert json.loads((folder / "result.json").read_text()) == first
    assert load_checkpoint(folder / "best.pt")[1]["epoch"] == first["best_epoch"]
    # The same seed must give the same scores.
    pd.testing.assert_frame_equal(
        history, pd.read_csv(tiny_data / "b" / "resnet18_seed42" / "history.csv")
    )
    assert second["val_macro_f1"] == first["val_macro_f1"]


def test_winner_has_the_best_mean_not_the_single_best_run():
    def run(arch, seed, score):
        return {"arch": arch, "seed": seed, "val_macro_f1": score, "parameters": 1}

    summary = choose_best(
        [
            run("lucky", 1, 0.99),
            run("lucky", 2, 0.80),
            run("steady", 1, 0.94),
            run("steady", 2, 0.95),
        ]
    )

    assert (summary["winner"], summary["best_seed"]) == ("steady", 2)


@pytest.mark.parametrize("stop_after", [1, 2])
def test_stopped_run_continues_with_the_same_result(tiny_data, monkeypatch, stop_after):
    config = Config(batch_size=8, head_epochs=1, max_epochs=3, pretrained=False)
    whole = train(config, tiny_data / "a", tiny_data, tiny_data / "raw")

    def save_then_stop(path, settings, **state):
        save_progress(path, settings, **state)
        if len(state["history"]) == stop_after:
            raise KeyboardInterrupt

    monkeypatch.setattr("models.classifier.train.save_progress", save_then_stop)
    with pytest.raises(KeyboardInterrupt):
        train(config, tiny_data / "b", tiny_data, tiny_data / "raw")
    monkeypatch.setattr("models.classifier.train.save_progress", save_progress)
    torch.rand(5)  # other work must not matter
    continued = train(config, tiny_data / "b", tiny_data, tiny_data / "raw")

    assert continued["history"] == whole["history"]
    assert continued["validation"] == whole["validation"]
    assert not (tiny_data / "b" / "resnet18_seed42" / "progress.pt").exists()
