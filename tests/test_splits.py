"""Phase 1: the split rules, and the split files saved in the repository."""

import json

import numpy as np
import pandas as pd
import pytest

from scripts.make_splits import SPLIT_DIR, assign_splits

LABELS = ["glioma", "meningioma", "notumor", "pituitary"]


@pytest.fixture
def images():
    """200 training images and 20 test images, spread evenly over the classes."""
    count = 220
    return pd.DataFrame(
        {
            "image_id": [f"id{i}" for i in range(count)],
            "image": [f"{i}.jpg" for i in range(count)],
            "mask": "",
            "label": [LABELS[i % 4] for i in range(count)],
            "plane": "axial",
            "split": ["train"] * 200 + ["test"] * 20,
        }
    )


def link(scores, a, b, value):
    scores[a, b] = scores[b, a] = value


def test_training_images_linked_to_test_are_removed(images):
    scores = np.eye(len(images))
    link(scores, 0, 200, 0.99)  # copy of a test image
    link(scores, 0, 4, 0.96)  # neighbour of that copy

    final = assign_splits(images, scores)["final"]

    assert final[0] == final[4] == "removed: similar to test"
    assert (final[200:] == "test").all()


def test_identical_training_images_with_different_labels_are_removed(images):
    scores = np.eye(len(images))
    link(scores, 0, 1, 1.0)

    final = assign_splits(images, scores)["final"]

    assert final[0] == final[1] == "removed: label conflict"


def test_validation_keeps_groups_whole_and_has_every_class(images):
    scores = np.eye(len(images))
    for start in range(0, 200, 8):
        link(scores, start, start + 4, 0.97)

    result = assign_splits(images, scores)
    pool = result[result["final"].isin(["train", "val"])]

    assert (pool.groupby("group")["final"].nunique() == 1).all()
    assert set(result.loc[result["final"] == "val", "label"]) == set(LABELS)


def test_same_seed_gives_same_split(images):
    scores = np.eye(len(images))
    first = assign_splits(images, scores, seed=1)
    second = assign_splits(images, scores, seed=1)
    other = assign_splits(images, scores, seed=2)

    assert first.equals(second)
    assert not first["final"].equals(other["final"])


@pytest.fixture(scope="module")
def saved():
    return {
        name: pd.read_csv(SPLIT_DIR / f"brisc_{name}.csv", keep_default_na=False)
        for name in ("train", "val", "test")
    }


def test_saved_splits_share_no_image_or_group(saved):
    for first, second in (("train", "val"), ("train", "test"), ("val", "test")):
        for column in ("image_id", "group"):
            assert set(saved[first][column]).isdisjoint(saved[second][column])


def test_saved_test_split_is_the_official_one(saved):
    test = saved["test"]
    assert test["label"].value_counts().to_dict() == {
        "glioma": 254,
        "meningioma": 306,
        "notumor": 140,
        "pituitary": 300,
    }
    assert test["image_id"].str.startswith("brisc2025_test_").all()


def test_saved_masks_exist_only_for_tumor_images(saved):
    for table in saved.values():
        assert ((table["mask"] == "") == (table["label"] == "notumor")).all()


def test_every_official_image_is_used_or_listed_as_removed(saved):
    removed = pd.read_csv(SPLIT_DIR / "brisc_removed.csv")
    used = sum(len(table) for table in saved.values())
    summary = json.loads((SPLIT_DIR / "brisc_summary.json").read_text())

    assert used + len(removed) == 6000
    assert sum(summary["removed"].values()) == len(removed)
