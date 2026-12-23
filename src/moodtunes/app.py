"""Connects the camera, the face reader, the music and the screen."""

from __future__ import annotations

import asyncio
import logging
import time
from functools import partial

import flet as ft

from . import views
from .camera import CameraFeed
from .imaging import decode
from .mood import MOODS, MoodTracker
from .player import Player
from .runtime import offload
from .state import State, Status
from .strings import ENGLISH, HEBREW
from .vision import FaceReader, Reading

FACE_LOST_AFTER = 2  # seconds without a face before asking for one
CAMERA_LOST_AFTER = 25  # seconds without a picture before giving up
MAX_FRAME_GAP = 1.0  # a longer pause counts as this many seconds

log = logging.getLogger(__name__)


class MoodTunes:
    def __init__(self, page: ft.Page):
        self._page = page
        self._texts = HEBREW
        self._state = State()
        self._reader = FaceReader()
        self._player = Player(page)
        self._camera = CameraFeed() if CameraFeed.is_supported(page) else None
        self._view: views.PlayerView | None = None  # None while on the welcome screen
        self._actions = views.Actions(
            start=self._start,
            switch_language=self._switch_language,
            choose=self._choose,
            toggle_mute=self._toggle_mute,
            new_tune=self._new_tune,
            recalibrate=self._recalibrate,
            retry_camera=self._run_camera,
        )

    def show_welcome(self) -> None:
        self._page.scroll = None  # so the content can be centred
        self._page.controls = [views.welcome(self._texts, self._actions)]
        self._page.update()

    def _show_player(self) -> None:
        self._view = views.PlayerView(self._texts, self._actions, self._camera.view if self._camera else None)
        self._page.scroll = ft.ScrollMode.AUTO
        self._page.controls = [self._view.root]
        self._refresh()

    def _refresh(self) -> None:
        if self._view:
            self._view.show(self._state)
            self._page.update()

    # Buttons

    async def _start(self, _: object = None) -> None:
        if self._view:
            return
        self._show_player()
        self._play_mood()
        self._page.run_task(self._run_clock)
        self._page.run_task(self._run_camera)
        for mood in MOODS:  # have the other tunes ready before they are needed
            await asyncio.sleep(1.5)
            await self._player.prepare(mood)

    def _switch_language(self, _: object = None) -> None:
        self._texts = ENGLISH if self._texts is HEBREW else HEBREW
        if self._view:
            self._show_player()
        else:
            self.show_welcome()

    def _choose(self, mood: str | None) -> None:
        """Play a mood by hand. Choosing it again returns to the camera."""
        self._state.chosen = None if mood == self._state.chosen else mood
        self._play_mood()
        self._refresh()

    def _recalibrate(self, _: object = None) -> None:
        self._state.tracker = MoodTracker()
        self._choose(None)

    def _toggle_mute(self, _: object = None) -> None:
        self._player.toggle_mute()
        self._state.muted = self._player.muted
        self._refresh()

    async def _new_tune(self, _: object = None) -> None:
        if self._view:
            self._view.set_composing(True)
            await self._player.new_tune()
            self._view.set_composing(False)

    def _play_mood(self) -> None:
        self._page.run_task(self._player.play, self._state.mood)

    # Background work

    async def _run_clock(self) -> None:
        while True:
            await asyncio.sleep(1)
            self._state.tick()

    async def _run_camera(self, _: object = None) -> None:
        """Open the camera and read faces until it fails."""
        self._set_status(Status.OPENING_CAMERA)
        try:
            if self._camera is None:
                raise RuntimeError("the camera is not supported on this platform")
            await self._camera.open()
            await self._read_faces(self._camera)
        except Exception as error:  # permission denied, no camera, unplugged...
            log.warning("Camera stopped: %s", error)
            self._set_status(Status.NO_CAMERA)

    async def _read_faces(self, camera: CameraFeed) -> None:
        last_frame = last_face = time.monotonic()
        self._set_status(Status.LOOKING_FOR_FACE)
        while True:
            try:
                picture = await camera.frame()
                reading = await offload(partial(self._read_picture, picture))
            except Exception as error:  # a single bad frame is no reason to stop
                if time.monotonic() - last_frame > CAMERA_LOST_AFTER:
                    raise
                log.debug("Skipped a frame: %s", error)
                await asyncio.sleep(0.3)
                continue

            now = time.monotonic()
            if reading:
                self._update_mood(reading, min(now - last_frame, MAX_FRAME_GAP))
                last_face = now
            elif now - last_face > FACE_LOST_AFTER:
                self._state.status = Status.LOOKING_FOR_FACE
            last_frame = now
            self._refresh()
            await asyncio.sleep(0.03)

    def _read_picture(self, picture: bytes) -> Reading | None:
        return self._reader.read(decode(picture))

    def _update_mood(self, reading: Reading, dt: float) -> None:
        state, before = self._state, self._state.mood
        state.tracker.update(reading.emotions, reading.eyes_open, dt)
        state.status = Status.CALIBRATING if state.tracker.calibrating else Status.READING
        if state.mood != before:
            self._play_mood()

    def _set_status(self, status: Status) -> None:
        self._state.status = status
        self._refresh()


def main(page: ft.Page) -> None:
    page.title = "MoodTunes"
    page.bgcolor = views.BACKGROUND
    page.padding = 20
    page.theme_mode = ft.ThemeMode.DARK
    page.fonts = {"Regular": "OpenSans-Regular.ttf", "Bold": "OpenSans-Bold.ttf"}
    page.theme = page.dark_theme = ft.Theme(color_scheme_seed=views.COLORS["calm"], font_family="Regular")
    MoodTunes(page).show_welcome()
