"""The two candidate classifiers. Both take (N, 3, 224, 224) and return 4 raw logits per image."""

from pathlib import Path

import torch
from torch import nn
from torchvision.models import (
    EfficientNet_B0_Weights,
    ResNet18_Weights,
    efficientnet_b0,
    resnet18,
)

# The order is fixed: position in this tuple = position in the model output.
CLASS_NAMES = ("glioma", "meningioma", "notumor", "pituitary")
ARCHITECTURES = ("resnet18", "efficientnet_b0")
DROPOUT = 0.3


def build_model(arch: str, pretrained: bool = True) -> nn.Module:
    """Load a network trained on ImageNet and give it a new 4-class head."""
    if arch == "resnet18":
        model = resnet18(weights=ResNet18_Weights.DEFAULT if pretrained else None)
        model.fc = _new_head(model.fc.in_features)
    elif arch == "efficientnet_b0":
        model = efficientnet_b0(weights=EfficientNet_B0_Weights.DEFAULT if pretrained else None)
        model.classifier = _new_head(model.classifier[1].in_features)
    else:
        raise ValueError(f"Unknown architecture {arch!r}. Choose from {ARCHITECTURES}.")
    return model


def _new_head(features: int) -> nn.Sequential:
    return nn.Sequential(nn.Dropout(DROPOUT), nn.Linear(features, len(CLASS_NAMES)))


def get_head(model: nn.Module) -> nn.Module:
    """Return the new classification layer, whatever the architecture calls it."""
    return model.fc if hasattr(model, "fc") else model.classifier


def save_checkpoint(path: Path, model: nn.Module, arch: str, **details) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "arch": arch,
            "class_names": list(CLASS_NAMES),
            "state_dict": model.state_dict(),
            **details,
        },
        path,
    )


def load_checkpoint(path: Path, device: str | torch.device = "cpu") -> tuple[nn.Module, dict]:
    """Rebuild a trained model. Returns the model in evaluation mode and its saved details."""
    # weights_only blocks a tampered file from running code.
    saved = torch.load(path, map_location=device, weights_only=True)
    if tuple(saved["class_names"]) != CLASS_NAMES:
        raise ValueError(f"{path} uses another class order: {saved['class_names']}")
    model = build_model(saved["arch"], pretrained=False)
    model.load_state_dict(saved.pop("state_dict"))
    return model.to(device).eval(), saved
