import pytest

from moodtunes.mood import MoodTracker
from moodtunes.state import State
from moodtunes.vision import EMOTIONS


def face(**strong):
    return dict.fromkeys(EMOTIONS, 0.0) | strong


NEUTRAL = face(neutral=0.7, sad=0.2, angry=0.1)


def watch(tracker, emotions, seconds, eyes=True, fps=5):
    for _ in range(int(seconds * fps)):
        tracker.update(emotions, eyes, 1 / fps)
    return tracker.mood


@pytest.mark.parametrize(
    "emotion, mood",
    [("happy", "happy"), ("sad", "sad"), ("surprise", "surprised"), ("angry", "angry"), ("neutral", "calm")],
)
def test_each_expression_gives_its_mood(emotion, mood):
    tracker = MoodTracker()
    assert watch(tracker, NEUTRAL, 4) == "calm"
    assert not tracker.calibrating
    assert watch(tracker, face(**{"neutral": 0.1, emotion: 0.9}), 4) == mood


def test_resting_face_that_looks_sad_counts_as_calm():
    gloomy = face(sad=0.6, neutral=0.4)
    assert watch(MoodTracker(calibrate=False), gloomy, 5) == "sad"
    assert watch(MoodTracker(), gloomy, 9) == "calm"


def test_closed_eyes_mean_sleepy_but_blinks_do_not():
    tracker = MoodTracker()
    watch(tracker, NEUTRAL, 4)
    for _ in range(6):
        watch(tracker, NEUTRAL, 0.4, eyes=False)
        assert watch(tracker, NEUTRAL, 2) == "calm"
    assert watch(tracker, NEUTRAL, 5, eyes=False) == "sleepy"


def test_eyes_are_ignored_when_glasses_hide_them():
    tracker = MoodTracker()
    assert watch(tracker, NEUTRAL, 12, eyes=False) == "calm"


def test_history_joins_seconds_of_the_same_mood():
    state = State()
    for chosen in (None, None, "happy", "happy", "happy", None):
        state.chosen = chosen
        state.tick()
    assert state.history == [("calm", 2), ("happy", 3), ("calm", 1)]
