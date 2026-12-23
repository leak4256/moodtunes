"""The two screens. They show state and report taps, and decide nothing."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

import flet as ft

from .mood import MOODS
from .state import State, Status
from .strings import Texts

BACKGROUND, CARD, TRACK = "#0F1218", "#1A1E26", "#2E343F"
WHITE, GREY = "#F0F3F5", "#A3ADB8"
COLORS = {
    "happy": "#FFC446",
    "calm": "#5CC8C4",
    "sad": "#6FA5F5",
    "surprised": "#F678C4",
    "angry": "#FF7F66",
    "sleepy": "#8CD270",
}
Handler = Callable[..., Any]


@dataclass(frozen=True)
class Actions:
    """What the buttons do."""

    start: Handler
    switch_language: Handler
    choose: Callable[[str | None], Awaitable[None]]
    toggle_mute: Handler
    new_tune: Handler
    recalibrate: Handler
    retry_camera: Handler


def _label(texts: Texts, value: str = "", size: int = 16, color: str = WHITE, **options: Any) -> ft.Text:
    return ft.Text(value, size=size, color=color, rtl=texts.rtl, **options)


def welcome(texts: Texts, actions: Actions) -> ft.Control:
    centered = ft.TextAlign.CENTER
    bar_heights = zip(MOODS, (46, 78, 58, 104, 70, 38), strict=True)
    logo = ft.Row(
        [ft.Container(width=16, height=height, border_radius=8, bgcolor=COLORS[mood]) for mood, height in bar_heights],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.END,
    )
    start = ft.Button(
        texts["start"],
        on_click=actions.start,
        bgcolor=COLORS["happy"],
        color=BACKGROUND,
        height=56,
        width=220,
        style=ft.ButtonStyle(text_style=ft.TextStyle(size=20, font_family="Bold")),
    )
    content = ft.Column(
        [
            logo,
            ft.Text("MoodTunes", size=46, font_family="Bold", color=WHITE),
            _label(texts, texts["tagline"], 22, COLORS["happy"]),
            ft.Container(_label(texts, texts["intro"], 17, text_align=centered), width=460),
            start,
            _label(texts, texts["privacy"], 14, GREY, text_align=centered),
            ft.TextButton(texts["language"], on_click=actions.switch_language),
        ],
        expand=True,
        spacing=18,
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return ft.SafeArea(content, expand=True)


class PlayerView:
    """The main screen: camera, current mood, scores and timeline."""

    def __init__(self, texts: Texts, actions: Actions, camera: ft.Control | None):
        self._texts, self._actions = texts, actions
        self._has_camera = camera is not None
        layout = ft.ResponsiveRow(
            [
                ft.Container(self._build_camera_side(camera), col={"xs": 12, "md": 7}),
                ft.Container(self._build_mood_panel(), col={"xs": 12, "md": 5}),
            ],
            rtl=texts.rtl,
            spacing=16,
            run_spacing=16,
        )
        header = self._row(
            ft.Text("MoodTunes", size=24, font_family="Bold", color=WHITE),
            ft.TextButton(texts["language"], on_click=actions.switch_language),
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )
        self.root = ft.SafeArea(ft.Column([header, layout], spacing=16))

    def show(self, state: State) -> None:
        """Copy the state to the controls."""
        texts, mood, color = self._texts, state.mood, COLORS[state.mood]
        self._source.value = texts["you_chose" if state.chosen else "face_says"]
        self._mood.value, self._mood.color = texts[mood], color
        self._tune.value = texts[f"tune_{mood}"]
        camera_works = self._has_camera and state.status is not Status.NO_CAMERA
        self._back.visible = state.chosen is not None and camera_works
        self._frame.border = ft.Border.all(3, color)
        for name, bar in self._bars.items():
            score = float(name == state.chosen) if state.chosen else state.tracker.scores[name]
            bar.value = round(score, 2)
        self._show_status(state, color)
        self._mute.icon = ft.Icons.VOLUME_OFF if state.muted else ft.Icons.VOLUME_UP
        self._new_tune.disabled = state.composing
        self._mute.tooltip = texts["unmute" if state.muted else "mute"]
        self._timeline.controls = [
            ft.Container(expand=seconds, bgcolor=COLORS[name], border_radius=4) for name, seconds in state.history
        ]

    def _show_status(self, state: State, color: str) -> None:
        reading = state.status is Status.READING
        self._status.visible = not reading
        self._status_text.value = "" if reading else self._texts[state.status.value]
        self._progress.visible = state.status is Status.CALIBRATING
        self._progress.value, self._progress.color = state.tracker.calibration_progress, color
        self._retry.visible = state.status is Status.NO_CAMERA and self._has_camera

    def _build_camera_side(self, camera: ft.Control | None) -> ft.Control:
        texts, actions = self._texts, self._actions
        self._status_text = _label(texts, text_align=ft.TextAlign.CENTER)
        self._progress = ft.ProgressBar(value=0, bgcolor=TRACK, bar_height=6, border_radius=3)
        self._retry = ft.Button(texts["retry"], on_click=actions.retry_camera)
        self._status = ft.Container(
            ft.Column(
                [self._status_text, self._progress, self._retry],
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.with_opacity(0.85, CARD),
            border_radius=12,
            padding=14,
            margin=16,
            alignment=ft.Alignment.CENTER,
        )
        layers: list[ft.Control] = [ft.Container(self._status, left=0, right=0, bottom=0)]
        if camera:
            layers.insert(0, ft.Container(camera, expand=True, alignment=ft.Alignment.CENTER))
        self._frame = ft.Container(
            ft.Stack(layers, expand=True),
            aspect_ratio=4 / 3,
            bgcolor=CARD,
            border_radius=18,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )
        self._mute = ft.IconButton(ft.Icons.VOLUME_UP, icon_color=WHITE, icon_size=28, on_click=actions.toggle_mute)
        self._new_tune = ft.TextButton(texts["new_tune"], icon=ft.Icons.AUTORENEW, on_click=actions.new_tune)
        recalibrate = ft.TextButton(
            texts["recalibrate"], icon=ft.Icons.CENTER_FOCUS_STRONG, on_click=actions.recalibrate
        )
        self._timeline = self._row(spacing=2, height=16)
        return ft.Column(
            [
                self._frame,
                self._row(self._mute, self._new_tune, recalibrate, wrap=True),
                self._row(_label(texts, texts["timeline"], 14, GREY)),
                self._timeline,
            ],
            spacing=14,
        )

    def _build_mood_panel(self) -> ft.Control:
        texts = self._texts
        self._source = _label(texts, color=GREY)
        self._back = ft.TextButton(texts["back"], on_click=partial(self._choose, None))
        self._mood = _label(texts, size=48, font_family="Bold")
        self._tune = _label(texts, size=20)
        self._bars = {
            mood: ft.ProgressBar(
                value=0, color=COLORS[mood], bgcolor=TRACK, bar_height=12, border_radius=6, expand=True
            )
            for mood in MOODS
        }
        content = ft.Column(
            [
                self._row(self._source, self._back, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, height=40),
                self._row(self._mood),
                self._row(_label(texts, texts["playing"], 15, GREY), self._tune, wrap=True),
                ft.Container(height=8),
                *(self._build_score(mood, bar) for mood, bar in self._bars.items()),
                self._row(_label(texts, texts["tap"], 14, GREY)),
            ],
            spacing=4,
        )
        return ft.Container(content, bgcolor=CARD, border_radius=18, padding=20)

    def _build_score(self, mood: str, bar: ft.ProgressBar) -> ft.Control:
        name = ft.Container(_label(self._texts, self._texts[mood], 17), width=92)
        return ft.Container(
            self._row(name, bar),
            padding=ft.Padding.symmetric(vertical=9, horizontal=8),
            border_radius=10,
            ink=True,
            on_click=partial(self._choose, mood),
        )

    async def _choose(self, mood: str | None, _: object = None) -> None:
        await self._actions.choose(mood)

    def _row(self, *controls: ft.Control, **options: Any) -> ft.Row:
        return ft.Row(list(controls), rtl=self._texts.rtl, **options)
