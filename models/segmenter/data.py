"""Load images with their tumor masks. Images without a tumor get an empty mask."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image

from backend.services.preprocessing import (
    SEGMENTER_SIZE,
    decode_image,
    find_frame,
    prepare_mask,
    to_model_square,
)
from models.common import RAW_DIR, SPLIT_DIR, move, random_grid, random_light


def load_split(
    split: str,
    split_dir: Path = SPLIT_DIR,
    raw_dir: Path = RAW_DIR,
    size: int = SEGMENTER_SIZE,
) -> tuple[torch.Tensor, torch.Tensor, pd.DataFrame]:
    """Load a whole split: uint8 images and 0/1 masks of shape (N, 1, size, size), and its table."""
    table = pd.read_csv(split_dir / f"brisc_{split}.csv", keep_default_na=False)

    def load(paths: tuple[str, str]) -> tuple[torch.Tensor, torch.Tensor]:
        image_path, mask_path = paths
        grey = decode_image((raw_dir / image_path).read_bytes())
        frame = find_frame(grey)
        image = to_model_square(grey, size, frame)
        if not mask_path:
            return image, torch.zeros_like(image)
        with Image.open(raw_dir / mask_path) as file:
            mask = np.asarray(file.convert("L"))
        return image, prepare_mask(mask, size, frame).to(torch.uint8)

    with ThreadPoolExecutor() as pool:
        pairs = list(pool.map(load, zip(table["image"], table["mask"], strict=True)))
    images, masks = zip(*pairs, strict=True)
    return torch.stack(images), torch.stack(masks), table


def augment(
    images: torch.Tensor, masks: torch.Tensor, generator: torch.Generator
) -> tuple[torch.Tensor, torch.Tensor]:
    """Move each image and its mask in exactly the same way, then relight the image only."""
    grid = random_grid(images, generator)
    return random_light(move(images, grid), generator), move(masks, grid, mode="nearest")
