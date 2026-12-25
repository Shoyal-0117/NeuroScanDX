import io
import os

import numpy as np
import pytest
from PIL import Image

from backend.services import passwords
from models.common import set_seed

# The real function is slow on purpose. Tests log in many times, so they use a fast setting.
passwords.COST = 2**4
passwords._NOBODY = passwords.hash_password("nobody")


@pytest.fixture(autouse=True)
def same_random_numbers_every_time():
    """A test must never pass or fail by luck. Set TEST_SEED to try other random numbers."""
    set_seed(int(os.environ.get("TEST_SEED", "0")))


@pytest.fixture
def scan() -> bytes:
    grey = np.zeros((180, 240), dtype=np.uint8)
    grey[30:150, 60:180] = 90
    grey[60:90, 100:140] = 240
    buffer = io.BytesIO()
    Image.fromarray(grey).save(buffer, "PNG")
    return buffer.getvalue()
