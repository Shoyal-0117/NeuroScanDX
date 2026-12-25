"""Phase 2: every image must reach the models in the same form, and bad files must fail clearly."""

import io

import numpy as np
import pytest
import torch
from PIL import Image

from backend.services.preprocessing import (
    CLASSIFIER_SIZE,
    IMAGENET_MEAN,
    IMAGENET_STD,
    MIN_SIDE,
    SEGMENTER_SIZE,
    InvalidImageError,
    decode_image,
    find_frame,
    prepare_image,
    prepare_mask,
    restore_map,
)


def encode(image: Image.Image, file_format: str = "PNG", **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, file_format, **options)
    return buffer.getvalue()


@pytest.fixture
def scan():
    """A 200x300 dark image with a bright 100x60 'head' and a brighter 'tumor' inside it."""
    grey = np.zeros((200, 300), dtype=np.uint8)
    grey[50:150, 120:180] = 100
    grey[80:100, 130:150] = 220
    return grey


@pytest.fixture
def tumor_mask():
    mask = np.zeros((200, 300), dtype=np.uint8)
    mask[80:100, 130:150] = 255
    return mask


# Decoding


@pytest.mark.parametrize("mode", ["L", "RGB", "RGBA", "P", "LA", "1"])
def test_every_colour_mode_becomes_greyscale(mode):
    grey = decode_image(encode(Image.new("L", (64, 48), 255).convert(mode)))

    assert grey.shape == (48, 64)
    assert grey.dtype == np.uint8
    assert (grey == 255).all()


def test_jpeg_is_accepted():
    assert decode_image(encode(Image.new("L", (64, 48), 90), "JPEG")).shape == (48, 64)


def test_16_bit_png_keeps_its_contrast():
    values = np.tile(np.linspace(0, 4000, 64, dtype=np.uint16), (64, 1))

    grey = decode_image(encode(Image.fromarray(values)))

    assert (grey.min(), grey.max()) == (0, 255)
    assert 120 < grey[0, 32] < 136


def test_transparent_area_becomes_black():
    grey = decode_image(encode(Image.new("RGBA", (64, 64), (255, 255, 255, 0))))
    assert grey.max() == 0


def test_phone_photo_rotation_is_applied():
    exif = Image.Exif()
    exif[0x0112] = 6  # stored sideways
    data = encode(Image.new("L", (64, 48)), "JPEG", exif=exif)
    assert decode_image(data).shape == (64, 48)


def noisy_png() -> bytes:
    noise = np.random.default_rng(0).integers(0, 255, (100, 100), dtype=np.uint8)
    return encode(Image.fromarray(noise))


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "not a readable"),
        (b"this is not an image", "not a readable"),
        (encode(Image.new("L", (64, 64)), "GIF"), "not a readable"),
        (noisy_png()[:3000], "damaged"),
        (encode(Image.new("L", (MIN_SIDE - 1, 100))), "too small"),
        (encode(Image.new("1", (6000, 6000))), "too large"),
    ],
    ids=["empty", "text", "gif", "cut off", "tiny", "huge"],
)
def test_bad_files_give_a_clear_error(data, message):
    with pytest.raises(InvalidImageError, match=message):
        decode_image(data)


# Model input


@pytest.mark.parametrize("size", [CLASSIFIER_SIZE, SEGMENTER_SIZE])
def test_image_shape_type_and_normalisation(scan, size):
    tensor = prepare_image(scan, size)

    assert tensor.shape == (3, size, size)
    assert tensor.dtype == torch.float32
    # The corner is padding, so it must equal black after normalisation.
    black = -torch.tensor(IMAGENET_MEAN) / torch.tensor(IMAGENET_STD)
    assert torch.allclose(tensor[:, 0, 0], black)


def test_border_size_does_not_change_the_result(scan):
    wider = np.pad(scan, ((40, 10), (0, 90)))
    assert torch.equal(prepare_image(scan, 224), prepare_image(wider, 224))


def test_proportions_are_kept(scan):
    # The head is 100 high and 60 wide, so it should fill 60% of the square's width.
    tensor = prepare_image(scan, 200)
    head = tensor[0] > tensor[0, 0, 0] + 0.5
    assert head.any(dim=0).sum().item() == pytest.approx(120, abs=2)
    assert head.any(dim=1).sum().item() == 200


def test_all_black_image_does_not_crash():
    assert torch.isfinite(prepare_image(np.zeros((50, 80), dtype=np.uint8), 224)).all()


# Masks


def test_mask_stays_on_the_tumor(scan, tumor_mask):
    frame = find_frame(scan)
    image = prepare_image(scan, SEGMENTER_SIZE, frame)[0]
    mask = prepare_mask(tumor_mask, SEGMENTER_SIZE, frame)

    assert mask.shape == (1, SEGMENTER_SIZE, SEGMENTER_SIZE)
    assert set(mask.unique().tolist()) == {0.0, 1.0}
    tumor_brightness = (220 / 255 - IMAGENET_MEAN[0]) / IMAGENET_STD[0]
    assert image[mask[0] == 1].median().item() == pytest.approx(tumor_brightness, abs=0.01)


def test_mask_of_another_size_is_rejected(scan):
    with pytest.raises(ValueError, match="Mask is"):
        prepare_mask(np.zeros((10, 10), dtype=np.uint8), 256, find_frame(scan))


def test_mask_can_be_mapped_back_to_the_original_image(scan, tumor_mask):
    frame = find_frame(scan)
    small = prepare_mask(tumor_mask, SEGMENTER_SIZE, frame)[0].numpy()

    restored = restore_map(small, frame) > 0.5
    truth = tumor_mask > 0

    assert restored.shape == scan.shape
    overlap = (restored & truth).sum() / (restored | truth).sum()
    assert overlap > 0.9
