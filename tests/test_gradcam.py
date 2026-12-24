"""Phase 6: the heatmap must match the prediction, and must point at what drives it."""

import pytest
import torch
from torch import nn

from models.classifier.model import ARCHITECTURES, build_model
from models.gradcam.gradcam import grad_cam


@pytest.mark.parametrize("arch", ARCHITECTURES)
def test_heatmap_shape_range_and_logits(arch):
    model = build_model(arch, pretrained=False).eval()
    image = torch.randn(1, 3, 224, 224)

    logits, heatmap = grad_cam(model, image)

    assert heatmap.shape == (7, 7)
    assert heatmap.min() >= 0 and heatmap.max() <= 1
    with torch.inference_mode():
        # Splitting the model must not change its answer.
        assert torch.allclose(logits, model(image)[0], atol=1e-5)
    assert all(parameter.grad is None for parameter in model.parameters())


class BrightSpotModel(nn.Module):
    """A tiny model whose class 1 score is simply the brightness of the image."""

    def __init__(self):
        super().__init__()
        self.features = nn.AvgPool2d(8)
        self.avgpool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(1, 2, bias=False)
        self.classifier.weight.data = torch.tensor([[-1.0], [1.0]])


def test_heatmap_points_at_the_deciding_area():
    image = torch.zeros(1, 1, 64, 64)
    image[:, :, 8:16, 40:48] = 1

    logits, heatmap = grad_cam(BrightSpotModel(), image)

    assert logits.argmax() == 1
    assert heatmap[1, 5] == 1
    assert heatmap.sum() == 1
    # The same spot speaks against class 0, so there is nothing to show for it.
    assert grad_cam(BrightSpotModel(), image, target=0)[1].sum() == 0
