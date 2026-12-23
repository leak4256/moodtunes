"""What the app knows, separate from how it is shown."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .mood import MoodTracker

MAX_HISTORY = 60


class Status(Enum):
    """Values are keys of the interface texts."""

    OPENING_CAMERA = "camera_wait"
    REOPENING_CAMERA = "camera_again"
    LOOKING_FOR_FACE = "looking"
    CALIBRATING = "relax"
    NO_CAMERA = "no_camera"
    READING = "reading"


@dataclass
class State:
    tracker: MoodTracker = field(default_factory=MoodTracker)
    status: Status = Status.OPENING_CAMERA
    chosen: str | None = None  # a mood picked by hand
    muted: bool = False
    composing: bool = False  # a new tune was asked for
    history: list[tuple[str, int]] = field(default_factory=list)  # (mood, seconds)

    @property
    def mood(self) -> str:
        return self.chosen or self.tracker.mood

    def tick(self) -> None:
        """Add one second of the current mood to the history."""
        if self.history and self.history[-1][0] == self.mood:
            self.history[-1] = (self.mood, self.history[-1][1] + 1)
        else:
            self.history = [*self.history, (self.mood, 1)][-MAX_HISTORY:]
