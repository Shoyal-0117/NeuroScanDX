"""Turn pipeline maps into PNG layers that the web page can stack and switch on or off."""

import base64
import io

import numpy as np
from PIL import Image, ImageFilter

MAX_SIDE = 1024  # keeps replies small. The analysis itself uses the full image

MASK_COLOUR = (45, 212, 191)
MASK_FILL_ALPHA = 45
HEAT_COLOURS = np.array([[88, 28, 135], [219, 39, 119], [249, 115, 22], [253, 224, 71]])
HEAT_MAX_ALPHA = 170


def _encode(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _shrink(image: Image.Image, method: Image.Resampling) -> Image.Image:
    scale = MAX_SIDE / max(image.size)
    if scale >= 1:
        return image
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, method)


def render_scan(grey: np.ndarray) -> str:
    return _encode(_shrink(Image.fromarray(grey), Image.Resampling.BILINEAR))


def render_heatmap(heatmap: np.ndarray) -> str:
    """Purple is weak and yellow is strong. Areas with no influence are transparent."""
    small = _shrink(Image.fromarray(heatmap.astype(np.float32)), Image.Resampling.BILINEAR)
    values = np.asarray(small).clip(0, 1)
    steps = np.linspace(0, 1, len(HEAT_COLOURS))
    channels = [np.interp(values, steps, HEAT_COLOURS[:, channel]) for channel in range(3)]
    layers = np.stack([*channels, values * HEAT_MAX_ALPHA], axis=-1)
    return _encode(Image.fromarray(layers.round().astype(np.uint8)))


def render_mask(mask: np.ndarray) -> str:
    """A light fill with a solid edge, so the tissue below stays visible."""
    small = _shrink(Image.fromarray(mask.astype(np.uint8) * 255), Image.Resampling.NEAREST)
    inside = np.asarray(small) > 0
    edge = inside & (np.asarray(small.filter(ImageFilter.MinFilter(5))) == 0)
    layers = np.zeros((*inside.shape, 4), dtype=np.uint8)
    layers[inside] = (*MASK_COLOUR, MASK_FILL_ALPHA)
    layers[edge] = (*MASK_COLOUR, 255)
    return _encode(Image.fromarray(layers))
