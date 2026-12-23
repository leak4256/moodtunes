"""Connects the camera, the face reader, the music and the screen."""

from __future__ import annotations

import asyncio
import logging
import time
from functools import partial

import flet as ft

from . import views
from .camera import CameraFeed
from .decoding import decode
from .mood import MOODS, MoodTracker
from .player import Player
from .runtime import offload
from .state import State, Status
from .strings import ENGLISH, HEBREW
from .vision import FaceReader, Reading

FACE_LOST_AFTER = 2  # seconds without a face before asking for one
FRAME_INTERVAL = 0.2  # seconds; reading faster only drains the battery
MAX_CAMERA_FAILURES = 6  # in a row, before asking the user for help
MAX_FRAME_GAP = 1.0  # a longer pause counts as this many seconds

log = logging.getLogger(__name__)


class MoodTunes:
    def __init__(self, page: ft.Page):
        self._page = page
        self._texts = HEBREW
        self._state = State()
        self._reader = FaceReader()
        self._bridge = asyncio.Lock()  # see camera.py
        self._player = Player(page, self._bridge)
        self._camera = CameraFeed(self._bridge) if CameraFeed.is_supported(page) else None
        self._started = False
        self._camera_running = False
        self._frames_read = 0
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

    async def run(self) -> None:
        self._page.on_app_lifecycle_state_change = self._on_lifecycle_change
        await self._show_screen()
        await asyncio.sleep(0.5)  # let the screen appear first
        await self._player.prepare(self._state.mood)  # so the music starts right away

    async def _show_screen(self) -> None:
        """Build the current screen again, for example in another language."""
        if self._started:
            camera = self._camera.view if self._camera else None
            self._view = views.PlayerView(self._texts, self._actions, camera)
            self._page.controls = [self._view.root]
            self._page.scroll = ft.ScrollMode.AUTO
        else:
            self._page.controls = [views.welcome(self._texts, self._actions)]
            self._page.scroll = None  # so the content can be centred
        await self._refresh()

    async def _refresh(self) -> None:
        async with self._bridge:
            if self._view:
                self._view.show(self._state)
            self._page.update()

    # Buttons

    async def _start(self, _: object = None) -> None:
        if self._started:
            return
        self._started = True
        await self._show_screen()
        self._play_mood()
        self._page.run_task(self._run_clock)
        self._page.run_task(self._run_camera)
        for mood in MOODS:  # have the other tunes ready before they are needed
            await asyncio.sleep(1.5)
            await self._player.prepare(mood)

    async def _switch_language(self, _: object = None) -> None:
        self._texts = ENGLISH if self._texts is HEBREW else HEBREW
        await self._show_screen()

    async def _choose(self, mood: str | None) -> None:
        """Play a mood by hand. Choosing it again returns to the camera."""
        self._state.chosen = None if mood == self._state.chosen else mood
        self._play_mood()
        await self._refresh()

    async def _recalibrate(self, _: object = None) -> None:
        self._state.tracker = MoodTracker()
        await self._choose(None)

    async def _toggle_mute(self, _: object = None) -> None:
        await self._player.toggle_mute()
        self._state.muted = self._player.muted
        await self._refresh()

    async def _new_tune(self, _: object = None) -> None:
        self._state.composing = True
        await self._refresh()
        await self._player.new_tune()
        self._state.composing = False
        await self._refresh()

    def _play_mood(self) -> None:
        self._page.run_task(self._player.play, self._state.mood)

    # Background work

    async def _run_clock(self) -> None:
        while True:
            await asyncio.sleep(1)
            self._state.tick()

    async def _run_camera(self, _: object = None) -> None:
        """Read faces, and reopen the camera when it stops.

        A camera can stop at any time: the screen locks, another app takes it,
        or the browser suspends the tab.
        """
        if self._camera is None:
            await self._set_status(Status.NO_CAMERA)
            return
        if self._camera_running:
            return
        self._camera_running = True
        failures = 0
        await self._set_status(Status.OPENING_CAMERA)
        while failures < MAX_CAMERA_FAILURES:
            frames_before = self._frames_read
            try:
                await self._camera.open()
                await self._read_faces(self._camera)
            except Exception as error:  # permission denied, camera taken, picture never arrived...
                log.warning("Camera stopped: %r", error)
            if not self._camera.has_opened:
                break  # it never worked, so trying again by itself will not help
            failures = 1 if self._frames_read > frames_before else failures + 1
            await self._set_status(Status.REOPENING_CAMERA)
            await asyncio.sleep(failures)
        self._camera_running = False
        await self._set_status(Status.NO_CAMERA)

    async def _read_faces(self, camera: CameraFeed) -> None:
        """Runs until the camera raises an error."""
        last_frame = last_face = time.monotonic()
        await self._set_status(Status.LOOKING_FOR_FACE)
        while True:
            started = time.monotonic()
            image = await decode(await camera.frame())
            reading = await offload(partial(self._reader.read, image))
            self._frames_read += 1

            now = time.monotonic()
            if reading:
                self._update_mood(reading, min(now - last_frame, MAX_FRAME_GAP))
                last_face = now
            elif now - last_face > FACE_LOST_AFTER:
                self._state.status = Status.LOOKING_FOR_FACE
            last_frame = now
            await self._refresh()
            await asyncio.sleep(max(0.03, FRAME_INTERVAL - (now - started)))

    def _on_lifecycle_change(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        """Bring the camera back when the user returns to the app."""
        gave_up = self._state.status is Status.NO_CAMERA
        if event.state == ft.AppLifecycleState.RESUME and gave_up and self._camera and self._camera.has_opened:
            self._page.run_task(self._run_camera)

    def _update_mood(self, reading: Reading, dt: float) -> None:
        state, before = self._state, self._state.mood
        state.tracker.update(reading.emotions, reading.eyes_open, dt)
        state.status = Status.CALIBRATING if state.tracker.calibrating else Status.READING
        if state.mood != before:
            self._play_mood()

    async def _set_status(self, status: Status) -> None:
        self._state.status = status
        await self._refresh()


async def main(page: ft.Page) -> None:
    ft.context.disable_auto_update()  # updates must wait for their turn, see camera.py
    page.title = "MoodTunes"
    page.bgcolor = views.BACKGROUND
    page.padding = 20
    page.theme_mode = ft.ThemeMode.DARK
    page.fonts = {"Regular": "OpenSans-Regular.ttf", "Bold": "OpenSans-Bold.ttf"}
    page.theme = page.dark_theme = ft.Theme(color_scheme_seed=views.COLORS["calm"], font_family="Regular")
    await MoodTunes(page).run()
