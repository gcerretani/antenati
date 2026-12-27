# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pages to search: a folder downloaded with antenati, or any folder of photos and scans."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from antenati.errors import InputError
from antenati.provenance import INDEX_FILENAME, MANIFEST_FILENAME

IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}


@dataclass(frozen=True)
class Page:
    path: Path
    number: int  # from 1, as in the whole register: a partial download may start from 40
    label: str
    canvas_id: str | None = None


def _natural(path: Path) -> list[tuple[int, int, str]]:
    """Photo 2 comes before photo 10."""
    return [(0, int(x), '') if x.isdigit() else (1, 0, x) for x in re.split(r'([0-9]+)', path.name.lower()) if x]


@lru_cache(maxsize=64)
def _positions(manifest: Path, _modified: int) -> dict[str, int]:
    canvases = json.loads(manifest.read_text(encoding='utf-8'))['sequences'][0]['canvases']
    return {str(c['@id']): n for n, c in enumerate(canvases, 1)}


def positions(folder: Path) -> dict[str, int]:
    """The place of each page in the whole register, by canvas ID. Empty for photos, or if the manifest is not there."""
    manifest = folder / MANIFEST_FILENAME
    try:
        return _positions(manifest, manifest.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return {}


def load_pages(folder: Path) -> list[Page]:
    """Pages in register order. A page listed by antenati but missing on disk is kept: it will be reported as not read."""
    index = folder / INDEX_FILENAME
    if index.exists():
        try:
            images = json.loads(index.read_text(encoding='utf-8'))['images']
            # Only the name counts: a doctored index must not make us send out files from other folders.
            places = positions(folder)
            numbers = [places.get(str(i.get('canvas_id'))) for i in images]
            known = [n for n in numbers if n is not None]
            if len(set(known)) != len(images):
                known = list(range(1, len(images) + 1))
            pages = [Page(folder / Path(i['filename']).name, n, str(i.get('label') or ''), i.get('canvas_id')) for n, i in zip(known, images, strict=True)]
            return sorted(pages, key=lambda p: p.number)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise InputError('bad_index', f'{index}: not a valid antenati index') from e
    files = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES and not p.name.startswith('.')), key=_natural)
    return [Page(p, n, p.stem) for n, p in enumerate(files, 1)]


def select_pages(pages: list[Page], ranges: str) -> list[Page]:
    """The pages listed in `ranges`, such as "18,19,40-45", counted from 1 as in the results. Those not downloaded are skipped."""
    wanted: set[int] = set()
    there = {p.number for p in pages}
    # People also write long dashes, and 1 3 or 1; 3
    tidy = re.sub(r'\s*[-\u2010-\u2015]\s*', '-', ranges.strip())
    for part in re.split(r'\s*[,;]\s*|\s+', tidy):
        m = re.fullmatch(r'([0-9]+)(?:-([0-9]+))?', part)
        if not m:
            raise InputError('bad_page_list', f'not a list of pages: {ranges!r}; write for example 18,19,40-45')
        first, last = sorted((int(m[1]), int(m[2] or m[1])))  # 5-2 is 2-5
        chosen = there & set(range(first, last + 1)) if last <= max(there, default=0) else set()
        if not chosen:
            raise InputError('bad_pages', f'no such pages: {part.strip()}; the folder has pages {page_ranges(there)}')
        wanted |= chosen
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
