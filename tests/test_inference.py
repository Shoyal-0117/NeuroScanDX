"""Phase 7: the pipeline joins the models correctly. Fake models make each case predictable."""

import numpy as np
import pytest
import torch
from torch import nn

from backend.services.inference import Pipeline
from models.classifier.model import CLASS_NAMES, build_model
from models.classifier.model import save_checkpoint as save_classifier
from models.segmenter.unet import UNet
from models.segmenter.unet import save_checkpoint as save_segmenter


class FakeClassifier(nn.Module):
    """Always gives the same logits."""

    def __init__(self, logits):
        super().__init__()
        self.features = nn.AvgPool2d(32)
        self.avgpool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(3, 4)
        self.classifier.weight.data.zero_()
        self.classifier.bias.data = torch.tensor(logits)


class FakeSegmenter(nn.Module):
    """Marks bright pixels as tumor, and counts how often it runs."""

    def __init__(self, bias=-1.5):
        super().__init__()
        self.bias = bias
        self.calls = 0

    def forward(self, x):
        self.calls += 1
        return (x[:, :1] + self.bias) * 20


@pytest.fixture
def scan():
    grey = np.zeros((180, 240), dtype=np.uint8)
    grey[30:150, 60:180] = 90
    grey[60:90, 100:140] = 240
    return grey


def test_tumor_prediction_gives_a_mask_in_the_right_place(scan):
    result = Pipeline(FakeClassifier([4.0, 0.0, 0.0, 0.0]), FakeSegmenter()).run_pipeline(scan)

    assert result.label == "glioma"
    assert result.confidence == pytest.approx(0.948, abs=0.001)
    assert list(result.probabilities) == list(CLASS_NAMES)
    assert sum(result.probabilities.values()) == pytest.approx(1)
    assert result.heatmap.shape == result.mask.shape == scan.shape
    truth = scan > 200
    assert (result.mask & truth).sum() / (result.mask | truth).sum() > 0.9
    assert not result.tumor_not_located


def test_no_tumor_skips_the_segmenter_but_keeps_the_heatmap(scan):
    segmenter = FakeSegmenter()
    result = Pipeline(FakeClassifier([0.0, 0.0, 4.0, 0.0]), segmenter).run_pipeline(scan)

    assert result.label == "notumor"
    assert result.mask is None
    assert segmenter.calls == 0
    assert result.heatmap.shape == scan.shape


def test_disagreement_and_low_confidence_are_flagged(scan):
    pipeline = Pipeline(FakeClassifier([1.0, 0.5, 0.0, 0.0]), FakeSegmenter(bias=-100.0))
    result = pipeline.run_pipeline(scan)

    assert result.low_confidence
    assert result.tumor_not_located


def test_real_architectures_load_from_files_and_run(scan, tmp_path):
    torch.manual_seed(0)
    save_classifier(tmp_path / "c.pt", build_model("resnet18", pretrained=False), "resnet18")
    save_segmenter(tmp_path / "s.pt", UNet((4, 8)), (4, 8))
    pipeline = Pipeline.from_files(tmp_path / "c.pt", tmp_path / "s.pt")

    first, second = pipeline.run_pipeline(scan), pipeline.run_pipeline(scan)

    assert first.probabilities == second.probabilities


def test_missing_model_file_has_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Model file is missing"):
        Pipeline.from_files(tmp_path / "c.pt", tmp_path / "s.pt")
