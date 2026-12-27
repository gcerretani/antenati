# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the user chose in the desktop app, kept in the private data folder. API keys are never here."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from antenati.errors import InputError
from antenati.filesystem import atomic_replace, read_shared_text, user_data_dir
from antenati.i18n import SUPPORTED

DEFAULTS: dict[str, Any] = {
    'service': 'openrouter',  # who reads the pages
    'download_folder': '',
    'max_cost': 0.50,  # USD for each search
    'quick': False,
    'highlight': True,
    'group_by': 'archive',  # the list of registers: archive, place or none
    'language': 'auto',  # auto, or one of those in i18n.py
    'theme': 'auto',  # auto, light or dark
    'shortcuts': True,  # single letters and figures as commands
    'ask_support': True,
    'support_after': '',  # not before this day, as 2026-12-31
}


CHOICES = {'language': ('auto', *SUPPORTED), 'theme': ('auto', 'light', 'dark'), 'group_by': ('archive', 'place', 'none')}  # the others are free

_lock = threading.Lock()  # the page may change two settings at the same moment


def _file() -> Path:
    return user_data_dir() / 'settings.json'


def _default_download_folder() -> str:
    documents = Path.home() / 'Documents'
    return str((documents if documents.is_dir() else Path.home()) / 'Antenati')


def _valid(key: str, value: Any) -> bool:
    return key in DEFAULTS and type(value) is type(DEFAULTS[key]) and (key not in CHOICES or value in CHOICES[key])


def load() -> dict[str, Any]:
    """Anything missing, damaged or of the wrong kind falls back to its default."""
    try:
        saved = json.loads(read_shared_text(_file()))
    except (OSError, ValueError):
        saved = {}
    known = {k: v for k, v in saved.items() if _valid(k, v)} if isinstance(saved, dict) else {}
    settings = {**DEFAULTS, **known}
    settings['download_folder'] = settings['download_folder'] or _default_download_folder()
    return settings


def update(changes: dict[str, Any]) -> dict[str, Any]:
    if type(changes.get('max_cost')) is int:
        changes['max_cost'] = float(changes['max_cost'])  # JSON does not tell 1.0 from 1
    for key, value in changes.items():
        if not _valid(key, value):
            raise InputError('bad_setting', f'not a setting: {key}')
    path = _file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _lock:
        settings = {**load(), **changes}
        temporary = path.with_suffix(f'.{os.getpid()}')
        temporary.write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
        atomic_replace(temporary, path)
    return settings
