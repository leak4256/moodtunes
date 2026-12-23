"""Plays the current mood's loop and crossfades to the next one."""

from __future__ import annotations

import asyncio
import random

import flet as ft
import flet_audio as fta

from .music import compose, to_wav
from .runtime import offload

VOLUME = 0.9
FADE_SECONDS = 1.2
FADE_STEPS = 12


class Player:
    def __init__(self, page: ft.Page):
        self._page = page
        self._tracks: dict[str, fta.Audio] = {}
        self._lock = asyncio.Lock()
        self._wanted: str | None = None
        self._playing: str | None = None
        self.muted = False

    async def prepare(self, mood: str) -> None:
        """Compose the mood's tune, unless there already is one."""
        if mood not in self._tracks:
            await self._compose(mood)

    async def play(self, mood: str) -> None:
        """Fade to `mood`. If several requests arrive, only the latest wins."""
        self._wanted = mood
        async with self._lock:
            if self._wanted != mood or self._playing == mood:
                return
            await self.prepare(mood)
            old = self._tracks[self._playing] if self._playing else None
            new = self._tracks[mood]
            await new.play()
            self._playing = mood
            await self._crossfade(old, new)
            if old:
                await old.pause()

    async def new_tune(self) -> None:
        """Replace the current tune with a fresh one in the same mood."""
        async with self._lock:
            mood = self._playing
            if mood is None:
                return
            await self._crossfade(self._tracks[mood], None)
            await self._tracks[mood].pause()
            await self._compose(mood)
            await self._tracks[mood].play()
            await self._crossfade(None, self._tracks[mood])

    def toggle_mute(self) -> None:
        self.muted = not self.muted
        if self._playing:
            self._set_volume(self._tracks[self._playing], VOLUME)

    async def _compose(self, mood: str) -> None:
        seed = random.randrange(2**31)
        wav = await offload(lambda: to_wav(compose(mood, seed)))
        old = self._tracks.get(mood)
        self._tracks[mood] = fta.Audio(src=wav, volume=0, release_mode=fta.ReleaseMode.LOOP)
        self._page.services.append(self._tracks[mood])
        if old:
            self._page.services.remove(old)
        self._page.update()

    async def _crossfade(self, old: fta.Audio | None, new: fta.Audio | None) -> None:
        for step in range(1, FADE_STEPS + 1):
            share = step / FADE_STEPS
            if old:
                self._set_volume(old, VOLUME * (1 - share))
            if new:
                self._set_volume(new, VOLUME * share)
            await asyncio.sleep(FADE_SECONDS / FADE_STEPS)

    def _set_volume(self, track: fta.Audio, volume: float) -> None:
        track.volume = 0 if self.muted else volume
        track.update()
