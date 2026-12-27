# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Page images prepared for the models."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps

# The .deb runs with the Pillow of the system, that on Ubuntu 22.04 is older than Image.Resampling.
LANCZOS = getattr(Image, 'Resampling', Image).LANCZOS


def load(path: Path) -> Image.Image:
    img: Image.Image = Image.open(path)
    img = ImageOps.exif_transpose(img)
    return img.convert('RGB')


def encode(img: Image.Image, max_side: int | None, quality: int = 90) -> bytes:
    if max_side and max(img.size) > max_side:
        img = img.copy()
        img.thumbnail((max_side, max_side), LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=quality)
    return buf.getvalue()


def make_bands(img: Image.Image, n: int, max_side: int | None, overlap: float = 0.12) -> list[bytes]:
    """`n` overlapping full-width bands: larger writing, and no table row is ever split."""
    if n <= 1:
        return [encode(img, max_side)]
    w, h = img.size
    m = overlap * h / 2
    return [encode(img.crop((0, max(0, round(i * h / n - m)), w, min(h, round((i + 1) * h / n + m)))), max_side) for i in range(n)]
