"""Find repeated images, including resized, re-cropped and mirrored copies.

A file hash only finds byte-for-byte copies, and a perceptual hash misses mirrored ones. So every
image is shrunk to 64x64 and compared with every other image using correlation: 1.0 means the same
picture, regardless of brightness and contrast.
"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

# Chosen by looking at real BRISC pairs (see docs/DATASETS.md).
SAME_IMAGE = 0.98  # the same slice, possibly resized or mirrored
SAME_PATIENT = 0.95  # mostly neighbouring slices of one patient

SIZE = 64


def crop_to_head(image: np.ndarray) -> np.ndarray:
    """Cut away the dark border, so different margins do not hide a copy."""
    bright = image > 20
    rows = np.flatnonzero(bright.mean(axis=1) > 0.02)
    cols = np.flatnonzero(bright.mean(axis=0) > 0.02)
    if len(rows) == 0 or len(cols) == 0:
        return image
    return image[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]


def fingerprint(path: Path) -> np.ndarray:
    """Return two normalised 64x64 versions of the image: full and cropped to the head."""
    with Image.open(path) as image:
        grey = np.asarray(image.convert("L"))
    versions = []
    for array in (grey, crop_to_head(grey)):
        small = Image.fromarray(array).resize((SIZE, SIZE), Image.Resampling.BILINEAR)
        values = np.asarray(small, dtype=np.float32)
        values = values - values.mean()
        versions.append(values / (np.linalg.norm(values) + 1e-8))
    return np.stack(versions)


def fingerprint_all(paths: list[Path]) -> np.ndarray:
    """Fingerprint many images in parallel. Shape: (images, 2, 64, 64)."""
    with ProcessPoolExecutor() as pool:
        return np.stack(list(pool.map(fingerprint, paths, chunksize=64)))


def similarity(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Best correlation of each image in `a` with each in `b`, also trying `b` mirrored."""
    best = np.full((len(a), len(b)), -1.0, dtype=np.float32)
    for version in range(a.shape[1]):
        left = a[:, version].reshape(len(a), -1)
        for right in (b[:, version], b[:, version, :, ::-1]):
            np.maximum(best, left @ right.reshape(len(b), -1).T, out=best)
    return best


def group_similar(scores: np.ndarray, threshold: float) -> np.ndarray:
    """Give images the same group number when a chain of similar images connects them."""
    _, groups = connected_components(csr_matrix(scores >= threshold), directed=False)
    return groups
