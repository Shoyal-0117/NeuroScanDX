"""Turn an image file into model input. Training and the API must both use this module.

Steps: decode -> greyscale -> trim the dark border -> pad to a square -> resize -> normalise.

Trimming and padding matter because image shape differs between classes in BRISC. Without them a
model could learn the shape of the picture instead of the tumor.
"""

import io
from dataclasses import dataclass

import numpy as np
import torch
from PIL import Image, ImageOps, UnidentifiedImageError

CLASSIFIER_SIZE = 224
SEGMENTER_SIZE = 256

# The pretrained models were trained with these values.
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

ALLOWED_FORMATS = ("PNG", "JPEG")
MIN_SIDE = 32
MAX_PIXELS = 25_000_000

# A row or column belongs to the head if over 2% of its pixels are brighter than 20 of 255.
DARK_LEVEL = 20
MIN_BRIGHT_SHARE = 0.02


class InvalidImageError(ValueError):
    """The file cannot be used. The message is safe to show to the user."""


@dataclass(frozen=True)
class Frame:
    """Remembers how an image was trimmed and padded, so results can be mapped back."""

    height: int  # original image
    width: int
    top: int  # trimmed area inside the original image
    left: int
    box_height: int
    box_width: int

    @property
    def side(self) -> int:
        return max(self.box_height, self.box_width)

    @property
    def pad_top(self) -> int:
        return (self.side - self.box_height) // 2

    @property
    def pad_left(self) -> int:
        return (self.side - self.box_width) // 2


def decode_image(data: bytes) -> np.ndarray:
    """Decode PNG or JPEG bytes to a greyscale uint8 array of shape (height, width)."""
    try:
        with Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS) as image:
            # The size is known before decoding, so a huge image is refused cheaply.
            if image.width * image.height > MAX_PIXELS:
                raise InvalidImageError("The image is too large.")
            if min(image.size) < MIN_SIDE:
                raise InvalidImageError("The image is too small.")
            image = ImageOps.exif_transpose(image)
            if image.mode.startswith("I"):  # 16-bit PNG, common for exported scans
                return _scale_to_uint8(np.asarray(image))
            if image.has_transparency_data:
                image = image.convert("RGBA")
                black = Image.new("RGBA", image.size, "black")
                image = Image.alpha_composite(black, image)
            return np.asarray(image.convert("L"))
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise InvalidImageError("The file is not a readable PNG or JPEG image.") from error
    except (OSError, SyntaxError, ValueError) as error:
        raise InvalidImageError("The image file is damaged.") from error


def _scale_to_uint8(values: np.ndarray) -> np.ndarray:
    values = values.astype(np.float32)
    low, high = values.min(), values.max()
    if high == low:
        return np.zeros(values.shape, dtype=np.uint8)
    return ((values - low) / (high - low) * 255).round().astype(np.uint8)


def find_frame(grey: np.ndarray) -> Frame:
    """Find the area that holds the head. Falls back to the whole image if all is dark."""
    height, width = grey.shape
    bright = grey > DARK_LEVEL
    rows = np.flatnonzero(bright.mean(axis=1) > MIN_BRIGHT_SHARE)
    cols = np.flatnonzero(bright.mean(axis=0) > MIN_BRIGHT_SHARE)
    if len(rows) == 0 or len(cols) == 0:
        return Frame(height, width, 0, 0, height, width)
    top, left = int(rows[0]), int(cols[0])
    return Frame(height, width, top, left, int(rows[-1]) + 1 - top, int(cols[-1]) + 1 - left)


def _to_square(array: np.ndarray, frame: Frame) -> np.ndarray:
    """Cut out the framed area and centre it on a black square."""
    square = np.zeros((frame.side, frame.side), dtype=array.dtype)
    bottom, right = frame.top + frame.box_height, frame.left + frame.box_width
    square[
        frame.pad_top : frame.pad_top + frame.box_height,
        frame.pad_left : frame.pad_left + frame.box_width,
    ] = array[frame.top : bottom, frame.left : right]
    return square


def to_model_square(grey: np.ndarray, size: int, frame: Frame | None = None) -> torch.Tensor:
    """Trim, pad and resize. Returns a uint8 tensor of shape (1, size, size)."""
    square = _to_square(grey, frame or find_frame(grey))
    resized = Image.fromarray(square).resize((size, size), Image.Resampling.BILINEAR)
    return torch.from_numpy(np.array(resized)).unsqueeze(0)


def normalise(pixels: torch.Tensor) -> torch.Tensor:
    """Turn 0-255 grey images (..., 1, H, W) into normalised model input (..., 3, H, W)."""
    mean = torch.tensor(IMAGENET_MEAN, device=pixels.device).view(3, 1, 1)
    std = torch.tensor(IMAGENET_STD, device=pixels.device).view(3, 1, 1)
    return (pixels.float() / 255 - mean) / std


def prepare_image(grey: np.ndarray, size: int, frame: Frame | None = None) -> torch.Tensor:
    """Return a normalised tensor of shape (3, size, size). The grey channel is repeated."""
    return normalise(to_model_square(grey, size, frame))


def prepare_mask(mask: np.ndarray, size: int, frame: Frame) -> torch.Tensor:
    """Return a 0/1 tensor of shape (1, size, size). Use the frame of the matching image."""
    if mask.shape != (frame.height, frame.width):
        raise ValueError(f"Mask is {mask.shape}, but its image is {(frame.height, frame.width)}.")
    binary = (mask > 127).astype(np.uint8)
    square = Image.fromarray(_to_square(binary, frame))
    # NEAREST keeps the mask strictly 0 or 1.
    resized = np.array(square.resize((size, size), Image.Resampling.NEAREST), dtype=np.float32)
    return torch.from_numpy(resized).unsqueeze(0)


def restore_map(values: np.ndarray, frame: Frame) -> np.ndarray:
    """Map a model output (square, 0 to 1) back onto the original image. Trimmed areas are 0."""
    square = Image.fromarray(values.astype(np.float32)).resize(
        (frame.side, frame.side), Image.Resampling.BILINEAR
    )
    box = np.asarray(square)[
        frame.pad_top : frame.pad_top + frame.box_height,
        frame.pad_left : frame.pad_left + frame.box_width,
    ]
    full = np.zeros((frame.height, frame.width), dtype=np.float32)
    full[frame.top : frame.top + frame.box_height, frame.left : frame.left + frame.box_width] = box
    return full
