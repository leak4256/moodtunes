import io
import wave

import numpy as np
import pytest

from moodtunes.instruments import RATE
from moodtunes.mood import MOODS
from moodtunes.music import compose, loop_length, to_wav


@pytest.mark.parametrize("mood", MOODS)
def test_music_is_clean_and_loops(mood):
    audio = compose(mood, seed=1)
    assert audio.shape == (loop_length(mood), 2)
    assert np.isfinite(audio).all() and np.abs(audio).max() < 1
    assert np.abs(audio[0] - audio[-1]).max() < 0.1
    assert np.array_equal(audio, compose(mood, seed=1))
    with wave.open(io.BytesIO(to_wav(audio))) as f:
        assert (f.getframerate(), f.getnframes()) == (RATE, len(audio))
