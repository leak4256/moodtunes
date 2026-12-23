"""One way to get frames from a phone, a tablet or a browser."""

from __future__ import annotations

import asyncio

import flet as ft
import flet_camera as fc

FRAME_TIMEOUT = 10  # seconds


class CameraFeed:
    """Phones stream frames; browsers cannot, so there we take quick snapshots."""

    def __init__(self) -> None:
        self._latest = b""
        self._arrived = asyncio.Event()
        self._streaming = False
        self.view = fc.Camera(expand=True, on_stream_image=self._on_image)

    @staticmethod
    def is_supported(page: ft.Page) -> bool:
        return page.web or page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)

    async def open(self) -> None:
        """Start the front camera, or any other if there is none."""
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
            return await asyncio.wait_for(self.view.take_picture(), FRAME_TIMEOUT)
        await asyncio.wait_for(self._arrived.wait(), FRAME_TIMEOUT)
        self._arrived.clear()
        return self._latest

    def _on_image(self, event: fc.CameraImageEvent) -> None:
        self._latest = event.bytes
        self._arrived.set()
