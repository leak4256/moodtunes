"""Plays the current mood's loop and crossfades to the next one."""

from __future__ import annotations

import asyncio
import random
import time

import flet as ft
import flet_audio as fta

from .music import compose, to_wav
from .runtime import offload

VOLUME = 0.9
FADE_SECONDS = 1.2
FADE_STEP_SECONDS = 0.1


class Player:
    def __init__(self, page: ft.Page, bridge: asyncio.Lock):
        self._page = page
        self._bridge = bridge  # see camera.py
        self._tracks: dict[str, fta.Audio] = {}
        self._lock = asyncio.Lock()  # one change of track at a time
        self._composing = asyncio.Lock()
        self._wanted: str | None = None
        self._playing: str | None = None
        self.muted = False

    async def prepare(self, mood: str) -> None:
        """Compose the mood's tune, unless there already is one."""
        async with self._composing:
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
            async with self._bridge:
                await new.play()
            self._playing = mood
            await self._crossfade(old, new)
            if old:
                async with self._bridge:
                    await old.pause()

    async def new_tune(self) -> None:
        """Replace the current tune with a fresh one in the same mood."""
        async with self._lock:
            mood = self._playing
            if mood is None:
                return
            await self._crossfade(self._tracks[mood], None)
            async with self._bridge:
                await self._tracks[mood].pause()
            await self._compose(mood)
            async with self._bridge:
                await self._tracks[mood].play()
            await self._crossfade(None, self._tracks[mood])

    async def toggle_mute(self) -> None:
        self.muted = not self.muted
        if self._playing:
            track = self._tracks[self._playing]
            track.volume = self._audible(VOLUME)
            async with self._bridge:
                track.update()

    async def _compose(self, mood: str) -> None:
        seed = random.randrange(2**31)
        wav = await offload(lambda: to_wav(compose(mood, seed)))
        new, old = fta.Audio(src=wav, volume=0, release_mode=fta.ReleaseMode.LOOP), self._tracks.get(mood)
        async with self._bridge:
            self._page.services.append(new)
            if old:
                self._page.services.remove(old)
            self._page.update()
        self._tracks[mood] = new

    async def _crossfade(self, old: fta.Audio | None, new: fta.Audio | None) -> None:
        started = time.monotonic()
        share = 0.0
        while share < 1:
            await asyncio.sleep(FADE_STEP_SECONDS)
            share = min(1.0, (time.monotonic() - started) / FADE_SECONDS)
            if old:
                old.volume = self._audible(VOLUME * (1 - share))
            if new:
                new.volume = self._audible(VOLUME * share)
            async with self._bridge:
                for track in (old, new):
                    if track:
                        track.update()

    def _audible(self, volume: float) -> float:
        return 0.0 if self.muted else volume
