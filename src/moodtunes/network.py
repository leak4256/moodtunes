"""Inference for the "mini-Xception" expression network, in plain NumPy.

Feature maps are arrays of shape (height, width, channels). Layer names follow
the original Keras model, so the weights can be traced back to it.
"""

from __future__ import annotations

import numpy as np

INPUT_SIZE = 64
RESIDUAL_BLOCKS = 4
BATCH_NORM_EPSILON = 1e-3
Weights = dict[str, np.ndarray]


class ExpressionNet:
    """Maps a 64x64 grey face to one probability per emotion."""

    def __init__(self, weights: Weights):
        self._weights = weights

    def __call__(self, face: np.ndarray) -> np.ndarray:
        x = (face[:, :, None].astype(np.float32) / 255 - 0.5) * 2
        for layer in (1, 2):
            x = _conv3x3(x, self._weights[f"conv2d_{layer}/kernel"])
            x = _relu(self._batch_norm(x, layer))
        for block in range(RESIDUAL_BLOCKS):
            x = self._residual_block(x, block)
        x = _conv3x3(_pad_edges(x), self._weights["conv2d_7/kernel"]) + self._weights["conv2d_7/bias"]
        return _softmax(x.mean(axis=(0, 1)))

    def _residual_block(self, x: np.ndarray, block: int) -> np.ndarray:
        """Two separable convolutions and a pool, plus a strided 1x1 shortcut."""
        first_norm = 3 * block + 3
        shortcut = x[::2, ::2] @ self._weights[f"conv2d_{block + 3}/kernel"][0, 0]
        shortcut = self._batch_norm(shortcut, first_norm)

        x = _relu(self._batch_norm(self._separable_conv(x, 2 * block + 1), first_norm + 1))
        x = self._batch_norm(self._separable_conv(x, 2 * block + 2), first_norm + 2)
        return _max_pool(x) + shortcut

    def _separable_conv(self, x: np.ndarray, layer: int) -> np.ndarray:
        name = f"separable_conv2d_{layer}"
        spatial = _depthwise3x3(_pad_edges(x), self._weights[f"{name}/depthwise_kernel"][..., 0])
        return spatial @ self._weights[f"{name}/pointwise_kernel"][0, 0]

    def _batch_norm(self, x: np.ndarray, layer: int) -> np.ndarray:
        name = f"batch_normalization_{layer}"
        mean, variance = self._weights[f"{name}/moving_mean"], self._weights[f"{name}/moving_variance"]
        scale, shift = self._weights[f"{name}/gamma"], self._weights[f"{name}/beta"]
        return (x - mean) / np.sqrt(variance + BATCH_NORM_EPSILON) * scale + shift


def _relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(x, 0)


def _softmax(x: np.ndarray) -> np.ndarray:
    x = np.exp(x - x.max())
    return x / x.sum()


def _pad_edges(x: np.ndarray) -> np.ndarray:
    return np.pad(x, ((1, 1), (1, 1), (0, 0)))


def _shifts3x3(x: np.ndarray) -> list[np.ndarray]:
    """The nine views of `x` seen by the nine positions of a 3x3 kernel."""
    height, width = x.shape[0] - 2, x.shape[1] - 2
    return [x[row : row + height, column : column + width] for row in range(3) for column in range(3)]


def _conv3x3(x: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    patches = np.concatenate(_shifts3x3(x), axis=2)
    return patches @ kernel.reshape(-1, kernel.shape[-1])


def _depthwise3x3(x: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    per_position = kernel.reshape(9, -1)
    return np.sum([view * weight for view, weight in zip(_shifts3x3(x), per_position, strict=True)], axis=0)


def _max_pool(x: np.ndarray) -> np.ndarray:
    """3x3 max pooling with stride 2 and TensorFlow's 'same' padding."""
    padding = []
    for side in x.shape[:2]:
        total = (-(-side // 2) - 1) * 2 + 3 - side
        padding.append((total // 2, total - total // 2))
    x = np.pad(x, (*padding, (0, 0)), constant_values=-np.inf)
    return np.maximum.reduce([view[::2, ::2] for view in _shifts3x3(x)])
