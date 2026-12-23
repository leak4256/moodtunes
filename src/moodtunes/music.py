"""Composes a short, seamless loop for each mood.

The music answers the mood instead of copying it: it lifts you when you are
sad, wakes you when you are sleepy and cools you down when you are angry.
"""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass

import numpy as np

from . import instruments
from .instruments import RATE

TAIL = 2 * RATE  # ring-out, folded back into the start of the loop
STEPS_PER_BAR = 16
LOUDNESS = 0.13
Chord = tuple[int, ...]


@dataclass(frozen=True)
class Style:
    bpm: int
    scale: tuple[int, ...]  # MIDI notes the melody may use
    chords: tuple[Chord, ...]  # one per bar, as MIDI notes
    density: float  # chance of a melody note on each eighth
    kick: tuple[int, ...]  # drum hits, as sixteenth-note steps
    snare: tuple[int, ...]
    hat: tuple[int, ...]
    brightness: float
    swing: float = 0.0


STYLES = {
    "happy": Style(
        bpm=122,
        scale=(72, 74, 76, 79, 81, 84),
        chords=((60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)),
        density=0.62,
        kick=(0, 4, 8, 12),
        snare=(4, 12),
        hat=(2, 6, 10, 14),
        brightness=1.0,
    ),
    "calm": Style(
        bpm=78,
        scale=(69, 72, 74, 76, 79),
        chords=((53, 57, 60, 64), (52, 55, 59, 62), (62, 65, 69, 72), (60, 64, 67, 71)),
        density=0.30,
        kick=(0, 10),
        snare=(4, 12),
        hat=(0, 2, 4, 6, 8, 10, 12, 14),
        brightness=0.4,
        swing=0.18,
    ),
    "sad": Style(
        bpm=92,
        scale=(67, 72, 74, 76, 79),
        chords=((57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)),
        density=0.42,
        kick=(0, 8),
        snare=(12,),
        hat=(4, 8, 12),
        brightness=0.6,
    ),
    "surprised": Style(
        bpm=108,
        scale=(74, 76, 78, 80, 82, 84, 86),
        chords=((62, 66, 70), (64, 68, 72), (60, 64, 68), (62, 66, 70)),
        density=0.50,
        kick=(0, 6, 12),
        snare=(8,),
        hat=(3, 7, 11, 15),
        brightness=0.9,
    ),
    "angry": Style(
        bpm=66,
        scale=(62, 65, 67, 69, 72),
        chords=((50, 57, 62, 65), (58, 62, 65, 69), (53, 57, 60, 64), (48, 55, 60, 62)),
        density=0.26,
        kick=(0, 8),
        snare=(),
        hat=(4, 12),
        brightness=0.25,
    ),
    "sleepy": Style(
        bpm=132,
        scale=(71, 74, 76, 79, 81, 83),
        chords=((52, 55, 59), (60, 64, 67), (55, 59, 62), (62, 66, 69)),
        density=0.70,
        kick=(0, 4, 8, 12, 14),
        snare=(4, 12),
        hat=(2, 6, 10, 14, 15),
        brightness=1.1,
    ),
}


def compose(mood: str, seed: int | None = None, bars: int = 8) -> np.ndarray:
    """Return a stereo float32 loop. The same seed always gives the same tune."""
    return _Arrangement(STYLES[mood], bars, np.random.default_rng(seed)).render()


def loop_length(mood: str, bars: int = 8) -> int:
    """Length of a loop in samples."""
    return int(bars * 4 * 60 / STYLES[mood].bpm * RATE)


def to_wav(audio: np.ndarray) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(audio.shape[1])
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


class _Arrangement:
    """Places notes on two stereo tracks: one dry, one that feeds the reverb."""

    def __init__(self, style: Style, bars: int, rng: np.random.Generator):
        self._style, self._bars, self._rng = style, bars, rng
        self._step = 60 / style.bpm / 4  # seconds per sixteenth note
        self._length = int(bars * 4 * 60 / style.bpm * RATE)
        self._dry = np.zeros((self._length + TAIL, 2), np.float32)
        self._wet = np.zeros_like(self._dry)
        # A two-bar rhythm is reused, so the improvised melody sounds like a phrase.
        self._rhythm = rng.random(16) < style.density
        self._rhythm[0] = True
        self._degree = int(rng.integers(len(style.scale)))  # where the melody is on the scale

    def render(self) -> np.ndarray:
        for bar in range(self._bars):
            start = bar * STEPS_PER_BAR * self._step
            chord = self._style.chords[bar % len(self._style.chords)]
            self._add_pads(start, chord)
            self._add_bass_and_drums(start, chord)
            self._add_melody(start, chord, self._rhythm[8 * (bar % 2) :][:8])
        return self._master()

    def _add(self, sound: np.ndarray, at: float, gain: float, pan: float = 0.0, echo: float = 0.0) -> None:
        """Mix in a sound. `pan` runs from -1 (left) to 1 (right)."""
        start = int(at * RATE)
        sound = sound[: len(self._dry) - start]
        sides = np.array([1 - max(0, pan), 1 + min(0, pan)], np.float32)
        stereo = sound[:, None] * sides * gain
        self._dry[start : start + len(sound)] += stereo
        self._wet[start : start + len(sound)] += stereo * echo

    def _add_pads(self, start: float, chord: Chord) -> None:
        seconds = STEPS_PER_BAR * self._step + 0.3
        for note, pan in zip(chord, (-0.5, 0.5, 0.0, 0.3), strict=False):
            self._add(instruments.pad(note, seconds), start, gain=0.055, pan=pan, echo=0.5)

    def _add_bass_and_drums(self, start: float, chord: Chord) -> None:
        root = min(chord) - 12
        if root > 50:
            root -= 12
        for step in self._style.kick:
            at = start + step * self._step
            self._add(instruments.bass(root, 3 * self._step), at, gain=0.24)
            self._add(instruments.kick(), at, gain=0.42)
        for step in self._style.snare:
            self._add(instruments.snare(self._rng), start + step * self._step, gain=0.15, pan=0.1, echo=0.25)
        for step in self._style.hat:
            hit = instruments.hat(self._rng)
            self._add(hit, start + step * self._step, gain=0.05 + 0.02 * self._rng.random(), pan=-0.3)

    def _add_melody(self, start: float, chord: Chord, rhythm: np.ndarray) -> None:
        """A random walk on the scale that lands on a chord note on each downbeat."""
        style, rng = self._style, self._rng
        for eighth in np.flatnonzero(rhythm):
            self._degree = int(np.clip(self._degree + rng.integers(-2, 3), 0, len(style.scale) - 1))
            note = style.scale[self._degree]
            if eighth == 0:
                note = _nearest_chord_tone(note, style.scale, chord)
            delay = style.swing if eighth % 2 else 0
            at = start + (eighth + delay) * 2 * self._step
            sound = instruments.keys(note, 0.9, style.brightness)
            self._add(sound, at, gain=0.17 * rng.uniform(0.75, 1), pan=rng.uniform(-0.35, 0.35), echo=0.45)

    def _master(self) -> np.ndarray:
        """Add reverb, fold the ring-out into the start, and even out the loudness."""
        mix = self._dry + 0.5 * instruments.reverb(self._wet, self._rng)
        fade = RATE // 2
        mix[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
        loop = mix[: self._length].copy()
        loop[:TAIL] += mix[self._length :]
        return np.tanh(loop * (LOUDNESS / np.sqrt(np.mean(loop**2)))).astype(np.float32)


def _nearest_chord_tone(note: int, scale: tuple[int, ...], chord: Chord) -> int:
    def distance(candidate: int) -> tuple[int, int]:
        to_chord = min(abs((candidate - tone + 6) % 12 - 6) for tone in chord)
        return to_chord, abs(candidate - note)

    return min(scale, key=distance)
