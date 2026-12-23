"""Finds a face in camera frames and reads its expression.

Heavy libraries (OpenCV, TensorFlow, MediaPipe) are hard to ship to both
Android and the browser, so the two small models used here run on NumPy.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .cascade import Cascade
from .imaging import resize
from .network import INPUT_SIZE, ExpressionNet

EMOTIONS = ("angry", "disgust", "fear", "happy", "sad", "surprise", "neutral")
MODELS = Path(__file__).parent / "data" / "models.npz"

SEARCH_SIDE = 200  # longest side, in pixels, of the image that is searched
SURE_VOTES = 10  # this many votes make a face certain even without visible eyes
MISSES_BEFORE_TURNING = 3
TRACKING_SIMILARITY = 0.6


class Box(NamedTuple):
    x: float
    y: float
    size: float


@dataclass(frozen=True)
class Reading:
    emotions: dict[str, float]
    eyes_open: bool


class FaceReader:
    """Reads grey frames one after another.

    Some cameras deliver sideways frames, so other orientations are tried when
    no face shows up. A face is followed for a while even if the detector loses
    it, because closed eyes (which matter here) often confuse the detector.
    """

    def __init__(self, models: Path = MODELS):
        with np.load(io.BytesIO(models.read_bytes())) as file:
            data = {name: file[name] for name in file.files}
        self._net = ExpressionNet({k.removeprefix("net/"): v for k, v in data.items() if k.startswith("net/")})
        self._faces, self._eyes = Cascade(data, "face"), Cascade(data, "eye")
        self._quarter_turns = 0
        self._misses = 0
        self._tracked: tuple[Box, np.ndarray] | None = None  # last face and what it looked like

    def read(self, frame: np.ndarray) -> Reading | None:
        """Return what the most prominent face shows, or None without a face."""
        turns = self._quarter_turns
        if self._tracked is None and self._misses >= MISSES_BEFORE_TURNING:
            turns = (turns + self._misses - MISSES_BEFORE_TURNING + 1) % 4
        image = np.rot90(frame, turns)

        box = self._detect(image) or self._follow(image)
        if box is None:
            self._tracked = None
            self._misses += 1
            return None
        self._quarter_turns, self._misses = turns, 0
        probabilities = self._net(_crop(image, box, INPUT_SIZE, margin=0.06))
        emotions = {name: float(p) for name, p in zip(EMOTIONS, probabilities, strict=True)}
        return Reading(emotions, self._sees_open_eyes(image, box))

    def _detect(self, image: np.ndarray) -> Box | None:
        shrink = SEARCH_SIDE / max(image.shape)
        small = resize(image, round(image.shape[0] * shrink), round(image.shape[1] * shrink))
        shortest = min(small.shape)
        for found in self._faces.find(small, smallest=shortest // 5, largest=shortest):
            box = Box(found.x / shrink, found.y / shrink, found.size / shrink)
            # A new face must have visible eyes, which weeds out false alarms.
            if self._tracked or found.votes >= SURE_VOTES or self._sees_open_eyes(image, box):
                self._tracked = box, _crop(image, box, 32)
                return box
        return None

    def _follow(self, image: np.ndarray) -> Box | None:
        """Return the last box if its content still looks the same."""
        if self._tracked is None:
            return None
        box, before = self._tracked
        now = _crop(image, box, 32)
        if before.std() < 1 or now.std() < 1:
            return None
        similarity = np.corrcoef(before.ravel(), now.ravel())[0, 1]
        return box if similarity > TRACKING_SIMILARITY else None

    def _sees_open_eyes(self, image: np.ndarray, box: Box) -> bool:
        """The eye cascade only responds to open eyes."""
        x, y, size = box
        band = image[
            int(y + 0.18 * size) : int(y + 0.58 * size),
            int(x + 0.08 * size) : int(x + 0.92 * size),
        ]
        if min(band.shape) < 8:
            return False
        height = 60
        band = resize(band, height, round(height * band.shape[1] / band.shape[0]))
        return bool(self._eyes.find(band, smallest=26, largest=58, scale_step=1.12))


def _crop(image: np.ndarray, box: Box, side: int, margin: float = 0.0) -> np.ndarray:
    """Cut out the box, widened by `margin` on each side, as a side x side image."""
    x, y, size = box
    extra = size * margin
    left, top = int(max(0, x - extra)), int(max(0, y - extra))
    return resize(image[top : int(y + size + extra), left : int(x + size + extra)], side, side)
