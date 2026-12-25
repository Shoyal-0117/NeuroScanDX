import os

import pytest

from models.common import set_seed


@pytest.fixture(autouse=True)
def same_random_numbers_every_time():
    """A test must never pass or fail by luck. Set TEST_SEED to try other random numbers."""
    set_seed(int(os.environ.get("TEST_SEED", "0")))
