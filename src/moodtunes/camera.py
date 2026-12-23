"""One way to get frames from a phone, a tablet or a browser.

In the browser, Flet loses the answer of a running snapshot when any control is
updated meanwhile, and the camera then hangs. So everything that talks to the
page takes turns by holding the same lock, called the bridge.
"""

from __future__ import annotations

import asyncio

import flet as ft
import flet_camera as fc

FRAME_TIMEOUT = 8  # seconds
OPEN_TIMEOUT = 60  # seconds; the user may need time to give permission


class CameraFeed:
    """Phones stream frames; browsers cannot, so there we take quick snapshots."""

    def __init__(self, bridge: asyncio.Lock) -> None:
        self._bridge = bridge
        self._latest = b""
        self._arrived = asyncio.Event()
        self._streaming = False
        self.has_opened = False
        self.view = fc.Camera(expand=True, on_stream_image=self._on_image)

    @staticmethod
    def is_supported(page: ft.Page) -> bool:
        return page.web or page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)

    async def open(self) -> None:
        """Start the front camera, or any other if there is none."""
        await asyncio.wait_for(self._open(), OPEN_TIMEOUT)
        self.has_opened = True

    async def _open(self) -> None:
        cameras = await self.view.get_available_cameras()
        if not cameras:
            raise RuntimeError("no camera found")
        front = [camera for camera in cameras if camera.lens_direction == fc.CameraLensDirection.FRONT]
        await self.view.initialize((front or cameras)[0], fc.ResolutionPreset.MEDIUM, enable_audio=False)
        self._streaming = await self.view.supports_image_streaming()
        if self._streaming:
            await self.view.start_image_stream()

    async def frame(self) -> bytes:
        """Return the next picture as an encoded image."""
        if not self._streaming:
            async with self._bridge:
                return await asyncio.wait_for(self.view.take_picture(), FRAME_TIMEOUT)
        await asyncio.wait_for(self._arrived.wait(), FRAME_TIMEOUT)
        self._arrived.clear()
        return self._latest

    def _on_image(self, event: fc.CameraImageEvent) -> None:
        self._latest = event.bytes
        self._arrived.set()
