"""Grad-CAM, written by hand (Selvaraju et al., 2017).

It shows which areas raised the score of one class. Steps:
1. Run the image up to the last convolution layer and keep its feature maps.
2. Find how much the class score changes when each map changes (the gradient).
3. Average each gradient into one weight, and add the maps using those weights.
4. Keep positive values only, because they support the class.

The result is a coarse 7x7 map. It shows where the model is sensitive. It is not a tumor outline.
"""

import torch
from torch import nn


def split_model(model: nn.Module) -> tuple[nn.Module, nn.Module]:
    """Split a classifier after its last convolution layer into (features, decision)."""
    if hasattr(model, "layer4"):  # ResNet18
        features = nn.Sequential(
            model.conv1,
            model.bn1,
            model.relu,
            model.maxpool,
            model.layer1,
            model.layer2,
            model.layer3,
            model.layer4,
        )
        return features, nn.Sequential(model.avgpool, nn.Flatten(), model.fc)
    # EfficientNet-B0
    return model.features, nn.Sequential(model.avgpool, nn.Flatten(), model.classifier)


def grad_cam(
    model: nn.Module, image: torch.Tensor, target: int | None = None
) -> tuple[torch.Tensor, torch.Tensor]:
    """Explain one prediction.

    `image` has shape (1, 3, H, W). `target` is the class to explain, by default the predicted one.
    Returns the 4 raw logits and a heatmap from 0 to 1 at the size of the last layer. The model's
    own weights and gradients are not changed, so parallel calls are safe.
    """
    features, decision = split_model(model)
    with torch.enable_grad():
        maps = features(image).detach().requires_grad_(True)
        logits = decision(maps)[0]
        chosen = int(logits.argmax()) if target is None else target
        (gradients,) = torch.autograd.grad(logits[chosen], maps)

    weights = gradients.mean(dim=(2, 3), keepdim=True)
    heatmap = (weights * maps.detach()).sum(dim=1)[0].relu()
    if heatmap.max() > 0:
        heatmap = heatmap / heatmap.max()
    return logits.detach(), heatmap
