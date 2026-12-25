"""Loss and scores for segmentation. Pixel accuracy is never used, because background dominates."""

import torch
import torch.nn.functional as F


def dice_bce_loss(logits: torch.Tensor, masks: torch.Tensor, smooth: float = 1.0) -> torch.Tensor:
    """Cross-entropy judges each pixel. Dice judges the overlap, so small tumors still count."""
    logits = logits.float()
    probabilities = logits.sigmoid()
    overlap = (probabilities * masks).sum(dim=(1, 2, 3))
    total = probabilities.sum(dim=(1, 2, 3)) + masks.sum(dim=(1, 2, 3))
    dice = (2 * overlap + smooth) / (total + smooth)
    return F.binary_cross_entropy_with_logits(logits, masks) + (1 - dice).mean()


def dice_and_iou(predicted: torch.Tensor, truth: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Dice and IoU for each image, from 0/1 masks of shape (N, 1, H, W).

    An empty prediction for an image without a tumor scores 1. Any false tumor there scores 0.
    """
    predicted, truth = predicted.bool().flatten(1), truth.bool().flatten(1)
    overlap = (predicted & truth).sum(dim=1).float()
    union = (predicted | truth).sum(dim=1).float()
    both_empty = union == 0
    iou = torch.where(both_empty, 1.0, overlap / union.clamp_min(1))
    return 2 * iou / (1 + iou), iou
