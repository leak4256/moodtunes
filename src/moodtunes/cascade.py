"""Viola-Jones object detection with OpenCV's trained cascades, in plain NumPy.

A window slides over the image at several scales. Each window goes through a
series of increasingly strict stages, and most are rejected after a few cheap
tests. All windows of one scale are tested together as arrays.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from .imaging import resize

MIN_CONTRAST = 10  # windows flatter than this (walls, sky) are skipped


class Detection(NamedTuple):
    votes: int  # how many overlapping windows agreed
    x: float
    y: float
    size: float


class _Stage(NamedTuple):
    rects: np.ndarray  # (tests, 3 rectangles, [x, y, width, height, weight])
    thresholds: np.ndarray
    below: np.ndarray  # score of a test whose value is under its threshold
    above: np.ndarray
    limit: float  # total score a window needs to pass


class Cascade:
    def __init__(self, data: dict[str, np.ndarray], name: str):
        self._size = int(data[f"{name}/size"])
        ends = np.cumsum(data[f"{name}/stages"])
        rects = np.split(data[f"{name}/rects"], ends[:-1])
        stumps = np.split(data[f"{name}/stumps"], ends[:-1])
        self._stages = [
            _Stage(rect, stump[:, 0], stump[:, 1], stump[:, 2], float(limit))
            for rect, stump, limit in zip(rects, stumps, data[f"{name}/limits"], strict=True)
        ]

    def find(
        self,
        image: np.ndarray,
        smallest: int,
        largest: int,
        scale_step: float = 1.15,
        min_votes: int = 3,
    ) -> list[Detection]:
        """Find objects whose side is between `smallest` and `largest` pixels, best first."""
        hits = []
        window = float(max(smallest, self._size))
        while window <= min(largest, *image.shape):
            scale = self._size / window
            height, width = round(image.shape[0] * scale), round(image.shape[1] * scale)
            if min(height, width) >= self._size:
                corners = self._scan(resize(image, height, width), step=1 if scale < 0.5 else 2)
                hits += [(x / scale, y / scale, window) for y, x in corners]
            window *= scale_step
        found = [Detection(len(group), *np.mean(group, axis=0)) for group in _group(hits) if len(group) >= min_votes]
        return sorted(found, reverse=True)

    def _scan(self, image: np.ndarray, step: int) -> np.ndarray:
        """Return the (y, x) corners of all windows that pass every stage."""
        height, width = image.shape
        ys, xs = np.mgrid[0 : height - self._size + 1 : step, 0 : width - self._size + 1 : step]
        row = width + 1  # length of one integral image row
        corners = (ys * row + xs).ravel()

        integral = _integral(image)
        contrast = self._contrast(image, integral, corners)
        interesting = contrast > MIN_CONTRAST
        corners, contrast = corners[interesting], contrast[interesting]
        area = (self._size - 2) ** 2

        for stage in self._stages:
            if not len(corners):
                break
            x, y, w, h, weight = np.moveaxis(stage.rects, 2, 0)
            start = corners[:, None, None] + (y * row + x).astype(np.int64)
            sums = _rect_sums(integral, start, w.astype(np.int64), (h * row).astype(np.int64))
            values = (sums * weight).sum(axis=2)
            limits = stage.thresholds * (contrast * area)[:, None]
            scores = np.where(values < limits, stage.below, stage.above).sum(axis=1)
            passed = scores >= stage.limit
            corners, contrast = corners[passed], contrast[passed]
        return np.stack([corners // row, corners % row], axis=1)

    def _contrast(self, image: np.ndarray, integral: np.ndarray, corners: np.ndarray) -> np.ndarray:
        """Standard deviation of the pixels inside each window, without its border."""
        row, side = image.shape[1] + 1, self._size - 2
        inside = corners + row + 1
        mean = _rect_sums(integral, inside, side, side * row) / side**2
        squares = _integral(image.astype(np.float64) ** 2)
        mean_square = _rect_sums(squares, inside, side, side * row) / side**2
        return np.sqrt(np.maximum(mean_square - mean**2, 0))


def _integral(image: np.ndarray) -> np.ndarray:
    """Flattened summed-area table: any rectangle's sum takes four look-ups."""
    table = np.zeros((image.shape[0] + 1, image.shape[1] + 1), np.float64)
    table[1:, 1:] = image.cumsum(axis=0).cumsum(axis=1)
    return table.ravel()


def _rect_sums(integral: np.ndarray, start: np.ndarray, right: np.ndarray | int, down: np.ndarray | int) -> np.ndarray:
    return integral[start] - integral[start + right] - integral[start + down] + integral[start + down + right]


def _group(hits: list[tuple[float, float, float]]) -> list[list[tuple[float, float, float]]]:
    """Put windows of similar position and size together."""
    groups: list[list[tuple[float, float, float]]] = []
    for hit in hits:
        for group in groups:
            x, y, size = np.mean(group, axis=0)
            near = abs(hit[0] - x) < 0.25 * size and abs(hit[1] - y) < 0.25 * size
            if near and 0.65 < hit[2] / size < 1.55:
                group.append(hit)
                break
        else:
            groups.append([hit])
    return groups
