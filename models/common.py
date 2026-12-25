"""Training helpers shared by the classifier and the segmenter."""

import json
import math
import os
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SPLIT_DIR = ROOT / "data" / "splits"


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def _uniform(images: torch.Tensor, generator: torch.Generator, low: float, high: float):
    """One random number per image."""
    values = torch.rand(len(images), generator=generator).to(images.device)
    return values * (high - low) + low


def random_grid(images: torch.Tensor, generator: torch.Generator) -> torch.Tensor:
    """Give each image its own mild mirror, rotation, zoom and shift.

    Apply the result with `move`. Use the same grid for an image and its mask.
    """
    angle = _uniform(images, generator, -10, 10) * math.pi / 180
    zoom = _uniform(images, generator, 0.9, 1.1)
    mirror = torch.where(_uniform(images, generator, 0, 1) < 0.5, -1.0, 1.0)
    shift_x = _uniform(images, generator, -0.05, 0.05)
    shift_y = _uniform(images, generator, -0.05, 0.05)
    cos, sin = torch.cos(angle) * zoom, torch.sin(angle) * zoom
    matrix = torch.stack(
        [
            torch.stack([cos * mirror, -sin, shift_x], dim=1),
            torch.stack([sin * mirror, cos, shift_y], dim=1),
        ],
        dim=1,
    )
    return F.affine_grid(matrix, list(images.shape), align_corners=False)


def move(images: torch.Tensor, grid: torch.Tensor, mode: str = "bilinear") -> torch.Tensor:
    return F.grid_sample(images.float(), grid, mode=mode, padding_mode="zeros", align_corners=False)


def random_light(images: torch.Tensor, generator: torch.Generator) -> torch.Tensor:
    """Give each 0-255 image its own mild brightness and contrast."""
    contrast = _uniform(images, generator, 0.85, 1.15).view(-1, 1, 1, 1)
    brightness = _uniform(images, generator, 0.85, 1.15).view(-1, 1, 1, 1)
    mean = images.mean(dim=(1, 2, 3), keepdim=True)
    return (((images - mean) * contrast + mean) * brightness).clamp(0, 255)


def save_progress(path: Path, config: dict, **state) -> None:
    """Save everything needed to continue a run after a stop, including the random numbers."""
    random_state = {"cpu": torch.get_rng_state(), "cuda": torch.cuda.get_rng_state_all()}
    # Written next to the old file and then swapped, so a power cut cannot leave half a file.
    temporary = path.with_suffix(".tmp")
    torch.save({"config": json.dumps(config), "random": random_state, **state}, temporary)
    os.replace(temporary, path)


def load_progress(path: Path, config: dict) -> dict | None:
    """Return the saved state of a stopped run, or None if there is none with these settings."""
    if not path.exists():
        return None
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["config"] != json.dumps(config):
        return None
    torch.set_rng_state(state["random"]["cpu"])
    if torch.cuda.is_available() and state["random"]["cuda"]:
        torch.cuda.set_rng_state_all(state["random"]["cuda"])
    return state
