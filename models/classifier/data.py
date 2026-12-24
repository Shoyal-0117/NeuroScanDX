"""Load the classification images and make small random changes to training batches."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import torch

from backend.services.preprocessing import CLASSIFIER_SIZE, decode_image, to_model_square
from models.classifier.model import CLASS_NAMES
from models.common import RAW_DIR, SPLIT_DIR, move, random_grid, random_light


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
    """Randomly move and relight grey images from 0 to 255. Used for training only.

    Changes are mild, so the tumor stays visible.
    """
    return random_light(move(images, random_grid(images, generator)), generator)
