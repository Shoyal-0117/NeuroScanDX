"""Phase 1: copies must be found even when resized, re-bordered or mirrored."""

import numpy as np
import pytest
from PIL import Image

from scripts.duplicates import SAME_IMAGE, SAME_PATIENT, fingerprint, group_similar, similarity


def fake_scan(seed: int) -> Image.Image:
    """A dark image with a random smooth blob pattern in the middle, a bit like a head."""
    noise = np.random.default_rng(seed).integers(40, 255, (8, 8), dtype=np.uint8)
    head = Image.fromarray(noise).resize((160, 160), Image.Resampling.BICUBIC)
    canvas = Image.new("L", (200, 200))
    canvas.paste(head, (20, 20))
    return canvas


@pytest.fixture
def score(tmp_path):
    def compare(first: Image.Image, second: Image.Image) -> float:
        first.save(tmp_path / "a.png")
        second.save(tmp_path / "b.png")
        a, b = fingerprint(tmp_path / "a.png"), fingerprint(tmp_path / "b.png")
        return float(similarity(a[None], b[None])[0, 0])

    return compare


@pytest.mark.parametrize(
    "change",
    [
        lambda image: image.resize((120, 120)),
        lambda image: image.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        lambda image: image.crop((15, 15, 185, 185)),
        lambda image: image.point(lambda value: value * 0.8),
    ],
    ids=["resized", "mirrored", "smaller border", "darker"],
)
def test_changed_copy_is_still_the_same_image(score, change):
    assert score(fake_scan(1), change(fake_scan(1))) >= SAME_IMAGE


def test_different_images_do_not_match(score):
    assert score(fake_scan(1), fake_scan(2)) < SAME_PATIENT


def test_blank_image_does_not_crash_or_match(score):
    assert score(Image.new("L", (50, 50)), fake_scan(1)) < SAME_PATIENT


def test_groups_follow_chains():
    # 0 is like 1, and 1 is like 2, so all three belong together. 3 is alone.
    scores = np.eye(4)
    scores[0, 1] = scores[1, 0] = scores[1, 2] = scores[2, 1] = 0.96

    groups = group_similar(scores, SAME_PATIENT)

    assert groups[0] == groups[1] == groups[2] != groups[3]
