"""Synthesised instruments. Each function returns one mono note as an array."""

from __future__ import annotations

import numpy as np

RATE = 32000  # samples per second


def keys(midi: int, seconds: float, brightness: float) -> np.ndarray:
    """FM electric piano."""
    t, w = _time(seconds), _angular(midi)
    modulator = np.sin(w * 2 * t) * brightness * 1.4 * np.exp(-6 * t)
    return _fade(np.sin(w * t + modulator) * np.exp(-3.2 * t), 0.004, 0.05)


def pad(midi: int, seconds: float) -> np.ndarray:
    """Two slightly detuned voices with a few overtones."""
    t = _time(seconds)
    sound = np.zeros_like(t)
    for detune in (-0.06, 0.06):
        w = _angular(midi + detune)
        sound = sound + np.sin(w * t) + 0.3 * np.sin(2 * w * t) + 0.12 * np.sin(3 * w * t)
    return _fade(sound / 3, 0.25, 0.4)


def bass(midi: int, seconds: float) -> np.ndarray:
    t, w = _time(seconds), _angular(midi)
    warm = np.tanh(1.5 * np.sin(w * t) + 0.4 * np.sin(2 * w * t))
    return _fade(warm * np.exp(-1.8 * t), 0.006, 0.05)


def kick() -> np.ndarray:
    """A sine whose pitch drops quickly."""
    t = _time(0.3)
    return np.sin(2 * np.pi * (48 * t - 5 * np.exp(-28 * t))) * np.exp(-13 * t)


def snare(rng: np.random.Generator) -> np.ndarray:
    return _noise_hit(rng, seconds=0.2, decay=22, body=0.5)


def hat(rng: np.random.Generator) -> np.ndarray:
    return _noise_hit(rng, seconds=0.06, decay=70)


def reverb(mix: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Convolve a stereo mix with decaying noise, like the echo of a room."""
    length = int(1.4 * RATE)
    size = 1 << (len(mix) + length).bit_length()
    decay = np.exp(-4.5 * np.arange(length) / RATE)
    wet = np.empty_like(mix)
    for channel in range(mix.shape[1]):
        room = np.convolve(rng.normal(size=length) * decay, np.ones(6) / 6, "same")  # soften the highs
        room /= np.sqrt(np.sum(room**2))
        spectrum = np.fft.rfft(mix[:, channel], size) * np.fft.rfft(room, size)
        wet[:, channel] = np.fft.irfft(spectrum, size)[: len(mix)]
    return wet


def _angular(midi: float) -> float:
    """Angular frequency of a MIDI note (69 is A, 440 Hz)."""
    return 2 * np.pi * 440.0 * 2 ** ((midi - 69) / 12)


def _time(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE), dtype=np.float32) / RATE


def _fade(sound: np.ndarray, attack: float, release: float) -> np.ndarray:
    """Soften both ends, which would otherwise click."""
    start, end = int(attack * RATE), int(release * RATE)
    sound[:start] *= np.linspace(0, 1, start, dtype=np.float32)
    sound[-end:] *= np.linspace(1, 0, end, dtype=np.float32)
    return sound


def _noise_hit(rng: np.random.Generator, seconds: float, decay: float, body: float = 0.0) -> np.ndarray:
    t = _time(seconds)
    hiss = np.diff(rng.uniform(-1, 1, len(t) + 1)).astype(np.float32)
    return (0.6 * hiss + body * np.sin(2 * np.pi * 185 * t)) * np.exp(-decay * t)
