"""The full pipeline: classify, explain, and outline the tumor if one is predicted.

This module knows nothing about HTTP, so notebooks, tests and the API all use the same code.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from torch import nn

from backend.services.preprocessing import (
    CLASSIFIER_SIZE,
    SEGMENTER_SIZE,
    Frame,
    find_frame,
    prepare_image,
    restore_map,
)
from models.classifier.model import CLASS_NAMES
from models.classifier.model import load_checkpoint as load_classifier
from models.gradcam.gradcam import grad_cam
from models.segmenter.unet import THRESHOLD, UNet
from models.segmenter.unet import load_checkpoint as load_segmenter

NO_TUMOR = "notumor"
LOW_CONFIDENCE = 0.7


@dataclass(frozen=True)
class PipelineResult:
    """Everything the results page needs. All maps have the size of the uploaded image."""

    label: str
    confidence: float
    probabilities: dict[str, float]
    heatmap: np.ndarray  # 0 to 1
    mask: np.ndarray | None  # True where tumor is predicted. None if the U-Net did not run

    @property
    def low_confidence(self) -> bool:
        return self.confidence < LOW_CONFIDENCE

    @property
    def tumor_not_located(self) -> bool:
        """The classifier predicted a tumor, but the U-Net found none. The two disagree."""
        return self.mask is not None and not self.mask.any()


class Pipeline:
    """Holds both models, so they are loaded only once."""

    def __init__(
        self,
        classifier: nn.Module,
        segmenter: UNet,
        device: str | torch.device = "cpu",
        version: str = "unknown",
    ):
        self.version = version
        self.device = torch.device(device)
        self.classifier = classifier.to(self.device).eval()
        self.segmenter = segmenter.to(self.device).eval()

    @classmethod
    def from_files(
        cls, classifier_path: Path, segmenter_path: Path, device: str | torch.device = "cpu"
    ) -> "Pipeline":
        for path in (classifier_path, segmenter_path):
            if not path.is_file():
                raise FileNotFoundError(f"Model file is missing: {path}")
        # The start of each file's fingerprint, so a summary shows exactly which models made it.
        version = " / ".join(
            hashlib.sha256(path.read_bytes()).hexdigest()[:8]
            for path in (classifier_path, segmenter_path)
        )
        models = load_classifier(classifier_path)[0], load_segmenter(segmenter_path)[0]
        return cls(*models, device, version)

    def run_pipeline(self, grey: np.ndarray) -> PipelineResult:
        """Analyse one greyscale image from `decode_image` or `validate_upload`."""
        frame = find_frame(grey)
        image = prepare_image(grey, CLASSIFIER_SIZE, frame).unsqueeze(0).to(self.device)
        logits, heatmap = grad_cam(self.classifier, image)
        probabilities = logits.softmax(dim=0).cpu().tolist()
        best = int(np.argmax(probabilities))
        label = CLASS_NAMES[best]
        return PipelineResult(
            label=label,
            confidence=probabilities[best],
            probabilities=dict(zip(CLASS_NAMES, probabilities, strict=True)),
            heatmap=restore_map(heatmap.cpu().numpy(), frame).clip(0, 1),
            mask=None if label == NO_TUMOR else self.outline_tumor(grey, frame),
        )

    @torch.inference_mode()
    def outline_tumor(self, grey: np.ndarray, frame: Frame) -> np.ndarray:
        """Run only the U-Net. `run_pipeline` calls this when the classifier predicts a tumor."""
        image = prepare_image(grey, SEGMENTER_SIZE, frame).unsqueeze(0).to(self.device)
        probability = self.segmenter(image).sigmoid()[0, 0].cpu().numpy()
        return restore_map(probability, frame) > THRESHOLD
