"""U-Net, written by hand. Takes (N, 3, 256, 256) and returns one raw logit per pixel.

The left side shrinks the image to understand what is in it. The right side grows it back to say
where. Skip connections carry fine detail across, so tumor edges stay sharp.
"""

from pathlib import Path

import torch
from torch import nn

THRESHOLD = 0.5  # a pixel is tumor if sigmoid(logit) is above this
WIDTHS = (32, 64, 128, 256, 512)


class DoubleConv(nn.Sequential):
    """Two rounds of 3x3 convolution, batch norm and ReLU."""

    def __init__(self, inputs: int, outputs: int):
        layers = []
        for channels in (inputs, outputs):
            layers += [
                nn.Conv2d(channels, outputs, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(outputs),
                nn.ReLU(inplace=True),
            ]
        super().__init__(*layers)


class UNet(nn.Module):
    def __init__(self, widths: tuple[int, ...] = WIDTHS, dropout: float = 0.2):
        super().__init__()
        self.down = nn.ModuleList(
            DoubleConv(inputs, outputs)
            for inputs, outputs in zip((3, *widths[:-2]), widths[:-1], strict=True)
        )
        self.pool = nn.MaxPool2d(2)
        self.bottom = nn.Sequential(DoubleConv(widths[-2], widths[-1]), nn.Dropout2d(dropout))

        deep_to_shallow = widths[::-1]
        pairs = list(zip(deep_to_shallow[:-1], deep_to_shallow[1:], strict=True))
        self.grow = nn.ModuleList(
            nn.ConvTranspose2d(deep, shallow, kernel_size=2, stride=2) for deep, shallow in pairs
        )
        # Twice the channels go in, because the skip connection is joined on.
        self.up = nn.ModuleList(DoubleConv(shallow * 2, shallow) for _, shallow in pairs)
        self.output = nn.Conv2d(widths[0], 1, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        skips = []
        for block in self.down:
            x = block(x)
            skips.append(x)
            x = self.pool(x)
        x = self.bottom(x)
        for grow, block, skip in zip(self.grow, self.up, reversed(skips), strict=True):
            x = block(torch.cat([skip, grow(x)], dim=1))
        return self.output(x)


def save_checkpoint(path: Path, model: UNet, widths: tuple[int, ...], **details) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"widths": list(widths), "state_dict": model.state_dict(), **details}, path)


def load_checkpoint(path: Path, device: str | torch.device = "cpu") -> tuple[UNet, dict]:
    """Rebuild a trained U-Net. Returns it in evaluation mode with its saved details."""
    saved = torch.load(path, map_location=device, weights_only=True)
    model = UNet(tuple(saved["widths"]))
    model.load_state_dict(saved.pop("state_dict"))
    return model.to(device).eval(), saved
