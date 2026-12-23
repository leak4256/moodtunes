from pathlib import Path

import numpy as np
import pytest

from moodtunes.decoding import decode_with_pillow
from moodtunes.vision import FaceReader

# Eileen Collins, NASA portrait (public domain)
PHOTO = Path(__file__).parent / "astronaut.jpg"


@pytest.fixture(scope="module")
def photo():
    return decode_with_pillow(PHOTO.read_bytes())


@pytest.mark.parametrize("turns", range(4))
def test_smile_is_read_in_any_camera_orientation(photo, turns):
    reader = FaceReader()
    readings = [reader.read(np.rot90(photo, turns)) for _ in range(8)]
    assert readings[-1].emotions["happy"] > 0.9
    assert readings[-1].eyes_open


def test_no_face_in_noise_or_blank():
    reader = FaceReader()
    noise = np.random.default_rng(0).integers(0, 255, (300, 400)).astype(np.uint8)
    for _ in range(8):
        assert reader.read(noise) is None
        assert reader.read(np.zeros((300, 400), np.uint8)) is None


def test_a_vanished_face_is_not_tracked(photo):
    reader = FaceReader()
    assert reader.read(photo)
    assert reader.read(np.full_like(photo, 90)) is None
