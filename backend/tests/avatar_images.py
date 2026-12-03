# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The images the tests of the avatars put: written by Pillow, or by hand where Pillow would not.

An image Pillow writes, decoded and written again as an avatar is kept (US-3620), is the same: the
tests compare what the base holds to what they put. One whose header says more pixels than it
carries is written by hand, chunk by chunk, Pillow writing only the pixels it is given.
"""

import struct
import zlib
from io import BytesIO
from typing import Any

from PIL import Image

# The color of the images the tests put.
TEAL = (0, 128, 128)


def made(kind: str, size: tuple[int, int] = (1, 1), **written: Any) -> bytes:
    """Write an image of one color, in ``kind`` (``PNG``, ``JPEG``), with what Pillow is given."""
    image = BytesIO()
    Image.new("RGB", size, TEAL).save(image, kind, **written)
    return image.getvalue()


def chunk(kind: bytes, data: bytes) -> bytes:
    """Write a chunk of a PNG: its length, its kind, its data and their checksum."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png_saying(width: int, height: int) -> bytes:
    """Write a PNG whose header says ``width`` by ``height`` pixels, and that carries a few."""
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00" * 64))
        + chunk(b"IEND", b"")
    )


def opened(image: bytes) -> Image.Image:
    """Decode an image the service serves."""
    decoded = Image.open(BytesIO(image))
    decoded.load()
    return decoded


PNG = made("PNG")
JPEG = made("JPEG")
