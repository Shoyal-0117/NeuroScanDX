"""The box must surround the outline, and must not appear without one."""

import numpy as np

from backend.services.boxes import find_boxes


def make_mask(*areas) -> np.ndarray:
    mask = np.zeros((200, 100), dtype=bool)
    for rows, columns in areas:
        mask[rows, columns] = True
    return mask


def test_no_outline_gives_no_box():
    assert find_boxes(None) == []
    assert find_boxes(make_mask()) == []


def test_box_surrounds_the_outline_with_a_small_margin():
    # The margin is 1.5% of 200 pixels, so 3 pixels on each side.
    assert find_boxes(make_mask((slice(50, 80), slice(20, 60)))) == [(17, 47, 46, 36)]


def test_box_stays_inside_the_image():
    assert find_boxes(np.ones((200, 100), dtype=bool)) == [(0, 0, 100, 200)]


def test_separate_regions_get_their_own_box_and_specks_get_none():
    small = (slice(150, 170), slice(70, 90))
    large = (slice(20, 60), slice(10, 50))
    speck = (slice(100, 103), slice(5, 8))
    boxes = find_boxes(make_mask(small, large, speck))
    assert [(box.x, box.y) for box in boxes] == [(7, 17), (67, 147)]
