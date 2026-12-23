"""Turns encoded camera pictures into small grey images.

Devices use Pillow. The browser has its own decoder, which is faster and saves
downloading Pillow when the site opens.
"""

from __future__ import annotations

import io
from functools import partial

import numpy as np

from .runtime import IN_BROWSER, offload

MAX_SIDE = 400  # pixels; more detail does not help the detector


async def decode(data: bytes) -> np.ndarray:
    """Return an upright 2-D grey image with values 0..255."""
    if IN_BROWSER:
        return await _decode_in_browser(data)
    return await offload(partial(decode_with_pillow, data))


def decode_with_pillow(data: bytes) -> np.ndarray:
    from PIL import Image, ImageOps  # not installed in the browser

    with Image.open(io.BytesIO(data)) as picture:
        picture.draft("L", (MAX_SIDE, MAX_SIDE))  # lets the JPEG decoder skip detail
        grey = ImageOps.exif_transpose(picture).convert("L")
    grey.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.asarray(grey)


async def _decode_in_browser(data: bytes) -> np.ndarray:
    from js import Blob, OffscreenCanvas, createImageBitmap  # only exist in the browser
    from pyodide.ffi import to_js

    bitmap = await createImageBitmap(Blob.new(to_js([data])))
    scale = min(1.0, MAX_SIDE / max(bitmap.width, bitmap.height))
    width, height = round(bitmap.width * scale), round(bitmap.height * scale)
    context = OffscreenCanvas.new(width, height).getContext("2d")
    context.drawImage(bitmap, 0, 0, width, height)
    bitmap.close()
    pixels = np.asarray(context.getImageData(0, 0, width, height).data.to_py(), np.uint8)
    red_green_blue = pixels.reshape(height, width, 4)[:, :, :3]
    return (red_green_blue @ np.array([0.299, 0.587, 0.114])).astype(np.uint8)
