# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The colours of the desktop app: all in one file, complete in both themes, and readable."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from antenati.desktop.server import STATIC

CSS = STATIC / 'css'
COLOUR = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgb\(')


def _themes() -> dict[str, dict[str, str]]:
    light, dark = (CSS / 'theme.css').read_text(encoding='utf-8').split(':root[data-shown=dark]')
    values = [dict(re.findall(r'--([\w-]+): (#\w+|rgb\([^)]*\));', part)) for part in (light, dark)]
    return {'light': values[0], 'dark': {**values[0], **values[1]}}


THEMES = _themes()

# ruff: noqa: E501
# (text, ground): 7 is the strictest level of WCAG, 4.5 the usual one, 3 is for icons and borders
PAIRS = {
    7.0: [('ink', 'paper'), ('ink', 'ground'), ('ink', 'blue-tint'), ('ink', 'blue-chosen'), ('ink', 'stage'), ('soft', 'paper'), ('menu-ink', 'ground'), ('menu-ink', 'grey-tint'), ('green-ink', 'green-tint'),
          ('amber-ink', 'amber-tint'), ('red-ink', 'red-tint'), ('red-ink', 'paper'), ('toast-ink', 'toast'), ('tip-ink', 'tip'), ('tip-on-fill', 'tip-fill'), ('tip-soft', 'tip'), ('blue-ink', 'blue-chosen')],
    4.5: [('soft', 'ground'), ('soft', 'stage'), ('soft', 'blue-tint'), ('blue', 'paper'), ('blue', 'blue-tint'), ('blue', 'ground'), ('on-fill', 'blue-fill'), ('on-fill', 'blue-fill-hover'), ('on-fill', 'green-fill'),
          ('on-fill', 'amber-fill'), ('on-fill', 'red-fill'), ('disabled', 'paper'), ('toast-link', 'toast'), ('ink', 'marker-tool')],
    3.0: [('edge', 'paper'), ('green', 'paper'), ('amber', 'paper'), ('blue', 'track'), ('heart', 'ground'), ('heart', 'tip')],
}  # fmt: skip


def _light(colour: str) -> float:
    digits = colour[1:] if len(colour) == 7 else ''.join(2 * c for c in colour[1:])
    parts = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    red, green, blue = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


@pytest.mark.parametrize('theme', THEMES)
def test_text_can_be_read(theme: str) -> None:
    colours, poor = THEMES[theme], []
    for wanted, pairs in PAIRS.items():
        for text, ground in pairs:
            high, low = sorted((_light(colours[text]), _light(colours[ground])), reverse=True)
            contrast = (high + 0.05) / (low + 0.05)
            if contrast < wanted:
                poor.append(f'{text} on {ground}: {contrast:.2f}, not {wanted}')
    assert not poor


def test_colours_are_only_in_the_theme() -> None:
    others: list[Path] = [f for f in CSS.glob('*.css') if f.name != 'theme.css']
    assert {f.name: COLOUR.findall(f.read_text(encoding='utf-8')) for f in others} == {f.name: [] for f in others}


def test_every_name_exists() -> None:
    used = {name for f in CSS.glob('*.css') for name in re.findall(r'var\(--([\w-]+)', f.read_text(encoding='utf-8'))}
    assert used - set(THEMES['light']) == {'smooth', 'control', 'chip', 'thick'}  # not colours


def test_text_is_never_faded() -> None:
    """Opacity lowers the contrast without the test above noticing: only images, and what appears or disappears, may use it."""
    rules = [rule for f in CSS.glob('*.css') for rule in re.findall(r'([^{}]+){[^{}]*opacity: 0?\.\d', f.read_text(encoding='utf-8'))]
    assert {rule.strip().splitlines()[-1].strip() for rule in rules} == {'to', '.strip .unread img'}
