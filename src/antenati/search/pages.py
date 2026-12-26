# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pages to search: a folder downloaded with antenati, or any folder of photos and scans."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from antenati.errors import InputError
from antenati.provenance import INDEX_FILENAME

IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}


@dataclass(frozen=True)
class Page:
    path: Path
    number: int  # from 1
    label: str
    canvas_id: str | None = None


def _natural(path: Path) -> list[tuple[int, int, str]]:
    """Photo 2 comes before photo 10."""
    return [(0, int(x), '') if x.isdigit() else (1, 0, x) for x in re.split(r'([0-9]+)', path.name.lower()) if x]


def load_pages(folder: Path) -> list[Page]:
    """Pages in register order. A page listed by antenati but missing on disk is kept: it will be reported as not read."""
    index = folder / INDEX_FILENAME
    if index.exists():
        try:
            images = json.loads(index.read_text(encoding='utf-8'))['images']
            # Only the name counts: a doctored index must not make us send out files from other folders.
            return [Page(folder / Path(i['filename']).name, n, str(i.get('label') or ''), i.get('canvas_id')) for n, i in enumerate(images, 1)]
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise InputError('bad_index', f'{index}: not a valid antenati index') from e
    files = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES and not p.name.startswith('.')), key=_natural)
    return [Page(p, n, p.stem) for n, p in enumerate(files, 1)]


def select_pages(pages: list[Page], ranges: str) -> list[Page]:
    """The pages listed in `ranges`, such as "18,19,40-45", counted from 1 as in the results."""
    wanted: set[int] = set()
    for part in ranges.split(','):
        m = re.fullmatch(r'\s*([0-9]+)\s*(?:-\s*([0-9]+)\s*)?', part)
        if not m:
            raise InputError('bad_pages', f'not a list of pages: {ranges!r}; write for example 18,19,40-45')
        first, last = int(m[1]), int(m[2] or m[1])
        if not 1 <= first <= last <= len(pages):
            raise InputError('bad_pages', f'no such pages: {part.strip()}; the folder has pages 1 to {len(pages)}')
        wanted.update(range(first, last + 1))
    return [p for p in pages if p.number in wanted]


def page_ranges(numbers: Iterable[int]) -> str:
    """``3-5,9``: the opposite of `select_pages`."""
    ranges: list[list[int]] = []
    for number in sorted(set(numbers)):
        if ranges and ranges[-1][1] == number - 1:
            ranges[-1][1] = number
        else:
            ranges.append([number, number])
    return ','.join(str(a) if a == b else f'{a}-{b}' for a, b in ranges)
