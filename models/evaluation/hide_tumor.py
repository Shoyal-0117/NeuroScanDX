"""Paint over an area of a scan, using the surrounding tissue.

If a classifier really looks at the tumor, hiding it should change the answer to "no tumor".
"""

import torch
import torch.nn.functional as F

MARGIN = 4  # pixels around the mask that are hidden too, because tumor edges are blurred


def grow(masks: torch.Tensor, pixels: int = MARGIN) -> torch.Tensor:
    """Make 0/1 masks of shape (N, 1, H, W) wider by some pixels."""
    return F.max_pool2d(masks.float(), 2 * pixels + 1, stride=1, padding=pixels)


def _box_mean(values: torch.Tensor, width: int) -> torch.Tensor:
    """Mean over a square window. Rows first and then columns, which is much faster."""
    rows = F.avg_pool2d(values, (1, width), 1, (0, width // 2))
    return F.avg_pool2d(rows, (width, 1), 1, (width // 2, 0))


def paint_over(images: torch.Tensor, holes: torch.Tensor, smoothing: int = 60) -> torch.Tensor:
    """Fill the holes of uint8 images (N, 1, H, W) with a smooth blend of what surrounds them."""
    known = 1 - holes.float()
    result = images.float() * known
    filled = known.clone()
    width = 3
    while width < 2 * images.shape[-1]:
        # Fill each still empty pixel from the smallest neighbourhood that holds known pixels.
        weight = _box_mean(known, width)
        total = _box_mean(images.float() * known, width)
        ready = (filled == 0) & (weight > 1e-6)
        result = torch.where(ready, total / weight.clamp_min(1e-6), result)
        filled = torch.where(ready, 1.0, filled)
        width = 2 * width - 1
    for _ in range(smoothing):
        blurred = F.avg_pool2d(result, 5, 1, 2, count_include_pad=False)
        result = torch.where(holes > 0, blurred, result)
    return result.round().clamp(0, 255).to(torch.uint8)


def other_side(images: torch.Tensor, holes: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Move each hole to the opposite side of the head, for a control test.

    Returns the moved holes and a True/False value per image: usable if the moved hole misses the
    tumor and lies on the head. The control shows whether the painting itself changes the answer.
    """
    moved = holes.flip(-1)
    overlap = (moved * holes).flatten(1).sum(dim=1)
    size = moved.flatten(1).sum(dim=1)
    on_head = ((images > 15) * moved).flatten(1).sum(dim=1) > 0.8 * size
    return moved, (overlap == 0) & on_head & (size > 0)
