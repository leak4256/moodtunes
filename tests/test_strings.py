from moodtunes import strings
from moodtunes.mood import MOODS
from moodtunes.music import STYLES


def test_every_mood_has_music_and_texts():
    assert set(STYLES) == set(MOODS)
    assert set(strings.HEBREW) == set(strings.ENGLISH)
    assert all(m in strings.HEBREW and f"tune_{m}" in strings.HEBREW for m in MOODS)
