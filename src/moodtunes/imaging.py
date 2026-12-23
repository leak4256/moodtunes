"""Small image helpers. All images are 2-D grey arrays with values 0..255."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 400  # pixels; more detail does not help the detector


def decode(data: bytes) -> np.ndarray:
    """Decode a camera picture to a small, upright grey image."""
    with Image.open(io.BytesIO(data)) as picture:
        picture.draft("L", (MAX_SIDE, MAX_SIDE))  # lets the JPEG decoder skip detail
        grey = ImageOps.exif_transpose(picture).convert("L")
    grey.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.asarray(grey)


def resize(image: np.ndarray, height: int, width: int) -> np.ndarray:
    """Resize with bilinear interpolation."""
    top, bottom, down = _sample_points(height, image.shape[0])
    left, right, across = _sample_points(width, image.shape[1])
    image = image.astype(np.float32)
    rows = image[top] * (1 - down)[:, None] + image[bottom] * down[:, None]
    return rows[:, left] * (1 - across) + rows[:, right] * across


def _sample_points(new: int, old: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each new pixel: its two neighbours in the old image, and the mix between them."""
    position = np.clip((np.arange(new) + 0.5) * old / new - 0.5, 0, old - 1)
    before = np.minimum(position.astype(int), max(old - 2, 0))
    after = np.minimum(before + 1, old - 1)
    return before, after, (position - before).astype(np.float32)
