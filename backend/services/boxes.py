"""Boxes around the predicted tumor, taken from the U-Net's outline and not from the heatmap."""

from typing import NamedTuple

import numpy as np
from scipy import ndimage

SMALLEST_SHARE = 0.1  # of the largest region. Smaller specks get no box of their own
MARGIN = 0.015  # of the longer image side, so the line does not cover the tumor's edge


class Box(NamedTuple):
    """In pixels of the uploaded image, from its top left corner."""

    x: int
    y: int
    width: int
    height: int


def find_boxes(mask: np.ndarray | None) -> list[Box]:
    """One box per separate outlined region, largest first. No outline gives no box."""
    if mask is None or not mask.any():
        return []
    regions, _ = ndimage.label(mask)
    sizes = np.bincount(regions.ravel())
    sizes[0] = 0  # the background
    margin = round(MARGIN * max(mask.shape))
    found = ndimage.find_objects(regions)
    boxes = []
    for region in np.argsort(-sizes, kind="stable"):
        if sizes[region] < SMALLEST_SHARE * sizes.max():
            break
        rows, columns = found[region - 1]
        top, left = max(0, rows.start - margin), max(0, columns.start - margin)
        bottom = min(mask.shape[0], rows.stop + margin)
        right = min(mask.shape[1], columns.stop + margin)
        boxes.append(Box(left, top, right - left, bottom - top))
    return boxes
