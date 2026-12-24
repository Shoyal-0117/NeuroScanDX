"""Load the classification images and make small random changes to training batches."""

import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import torch
import torch.nn.functional as F

from backend.services.preprocessing import CLASSIFIER_SIZE, decode_image, to_model_square
from models.classifier.model import CLASS_NAMES

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SPLIT_DIR = ROOT / "data" / "splits"


def load_split(
    split: str, split_dir: Path = SPLIT_DIR, raw_dir: Path = RAW_DIR
) -> tuple[torch.Tensor, torch.Tensor, list[str]]:
    """Load a whole split into memory: uint8 images (N, 1, 224, 224), labels and image ids.

    The images fit easily in memory at this size, so each file is read only once.
    """
    table = pd.read_csv(split_dir / f"brisc_{split}.csv", keep_default_na=False)

    def load(path: str) -> torch.Tensor:
        return to_model_square(decode_image((raw_dir / path).read_bytes()), CLASSIFIER_SIZE)

    with ThreadPoolExecutor() as pool:
        images = torch.stack(list(pool.map(load, table["image"])))
    labels = torch.tensor([CLASS_NAMES.index(label) for label in table["label"]])
    return images, labels, table["image_id"].tolist()


def augment(images: torch.Tensor, generator: torch.Generator) -> torch.Tensor:
    """Give each image its own mirror, rotation, zoom, shift, brightness and contrast.

    Takes and returns grey images from 0 to 255. Changes are mild, so the tumor stays visible.
    Used for training only.
    """
    count, device = len(images), images.device

    def uniform(low: float, high: float) -> torch.Tensor:
        return torch.rand(count, generator=generator).to(device) * (high - low) + low

    angle = uniform(-10, 10) * math.pi / 180
    zoom = uniform(0.9, 1.1)
    mirror = torch.where(uniform(0, 1) < 0.5, -1.0, 1.0)
    cos, sin = torch.cos(angle) * zoom, torch.sin(angle) * zoom
    matrix = torch.stack(
        [
            torch.stack([cos * mirror, -sin, uniform(-0.05, 0.05)], dim=1),
            torch.stack([sin * mirror, cos, uniform(-0.05, 0.05)], dim=1),
        ],
        dim=1,
    )
    grid = F.affine_grid(matrix, list(images.shape), align_corners=False)
    moved = F.grid_sample(images.float(), grid, padding_mode="zeros", align_corners=False)

    contrast = uniform(0.85, 1.15).view(-1, 1, 1, 1)
    brightness = uniform(0.85, 1.15).view(-1, 1, 1, 1)
    mean = moved.mean(dim=(1, 2, 3), keepdim=True)
    return (((moved - mean) * contrast + mean) * brightness).clamp(0, 255)
