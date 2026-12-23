"""Turn expression probabilities into one stable mood."""

from __future__ import annotations

import math

MOODS = ("happy", "calm", "sad", "surprised", "angry", "sleepy")

CALIBRATION_SECONDS = 3.0
MIN_CALIBRATION_FRAMES = 4
EYES_CLOSED_SECONDS = 1.5
SMOOTHING_SECONDS = 0.4
# What a relaxed face should score after calibration.
AT_REST = {"happy": 0.08, "calm": 0.60, "sad": 0.10, "surprised": 0.08, "angry": 0.10}


class MoodTracker:
    """Learns a person's resting face, then follows the mood without flicker.

    A new mood must lead by `margin` for `hold` seconds before it takes over.
    """

    def __init__(self, margin: float = 0.08, hold: float = 0.6, calibrate: bool = True):
        self._margin, self._hold = margin, hold
        self.calibrating = calibrate
        self.mood = "calm"
        self.scores = dict.fromkeys(MOODS, 0.0) | {"calm": 1.0}

        self._gain = dict.fromkeys(AT_REST, 1.0)
        self._calibration_sums = dict.fromkeys(AT_REST, 0.0)
        self._calibration_time = 0.0
        self._calibration_frames = 0
        self._frames_with_eyes = 0

        self._watch_eyes = True
        self._eyes_closed_for = 0.0
        self._candidate = "calm"
        self._candidate_for = 0.0

    @property
    def calibration_progress(self) -> float:
        return min(1.0, self._calibration_time / CALIBRATION_SECONDS) if self.calibrating else 1.0

    def update(self, emotions: dict[str, float], eyes_open: bool, dt: float) -> str:
        """Feed one frame, `dt` seconds after the previous one. Returns the mood."""
        raw = _to_moods(emotions)
        if self.calibrating:
            self._calibrate(raw, eyes_open, dt)
        else:
            self._smooth(self._score(raw, eyes_open, dt), dt)
            self._decide(dt)
        return self.mood

    def _calibrate(self, raw: dict[str, float], eyes_open: bool, dt: float) -> None:
        self._calibration_time += dt
        self._calibration_frames += 1
        self._frames_with_eyes += eyes_open
        for mood, value in raw.items():
            self._calibration_sums[mood] += value
        if self._calibration_time < CALIBRATION_SECONDS or self._calibration_frames < MIN_CALIBRATION_FRAMES:
            return
        for mood, rest in AT_REST.items():
            usual = self._calibration_sums[mood] / self._calibration_frames
            self._gain[mood] = min(3.0, max(0.1, rest / (usual + 0.03)))
        # If the eyes are hard to see (glasses, dim light), do not judge by them.
        self._watch_eyes = self._frames_with_eyes >= 0.7 * self._calibration_frames
        self.calibrating = False

    def _score(self, raw: dict[str, float], eyes_open: bool, dt: float) -> dict[str, float]:
        weighted = {mood: value * self._gain[mood] for mood, value in raw.items()}
        total = sum(weighted.values()) or 1.0
        scores = {mood: value / total for mood, value in weighted.items()}

        eyes_closed = self._watch_eyes and not eyes_open
        self._eyes_closed_for = self._eyes_closed_for + dt if eyes_closed else 0.0
        # People often squint while laughing, so a smile outranks closed eyes.
        sleepy = self._eyes_closed_for >= EYES_CLOSED_SECONDS and scores["happy"] < 0.5
        if sleepy:
            scores = {mood: 0.2 * score for mood, score in scores.items()}
        return scores | {"sleepy": float(sleepy)}

    def _smooth(self, scores: dict[str, float], dt: float) -> None:
        blend = 1 - math.exp(-dt / SMOOTHING_SECONDS)
        for mood, score in scores.items():
            self.scores[mood] += (score - self.scores[mood]) * blend

    def _decide(self, dt: float) -> None:
        best = max(MOODS, key=self.scores.__getitem__)
        leads = best != self.mood and self.scores[best] >= self.scores[self.mood] + self._margin
        if not leads:
            self._candidate, self._candidate_for = self.mood, 0.0
        elif best != self._candidate:
            self._candidate, self._candidate_for = best, 0.0
        else:
            self._candidate_for += dt
            if self._candidate_for >= self._hold:
                self.mood = best


def _to_moods(emotions: dict[str, float]) -> dict[str, float]:
    """Reduce the network's seven emotions to the moods that have music."""
    return {
        "happy": emotions["happy"],
        "calm": emotions["neutral"],
        "sad": emotions["sad"] + 0.5 * emotions["fear"],
        "surprised": emotions["surprise"] + 0.5 * emotions["fear"],
        "angry": emotions["angry"] + emotions["disgust"],
    }
