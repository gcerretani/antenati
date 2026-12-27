# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Filesystem helpers for robust atomic writes."""

from __future__ import annotations

import logging
import os
import sys
import time
from os import PathLike
from pathlib import Path

logger = logging.getLogger(__name__)

_IS_WINDOWS = os.name == 'nt'
_REPLACE_ATTEMPTS = 10
_INITIAL_RETRY_DELAY = 0.02
_MAX_RETRY_DELAY = 0.5
_TRANSIENT_WINDOWS_ERRORS = {5, 32}


def read_shared_text(path: Path) -> str:
    """Read a file that another thread or program may be replacing: meanwhile, Windows denies access to it."""
    for attempt in range(_REPLACE_ATTEMPTS):
        try:
            return path.read_text(encoding='utf-8')
        except PermissionError:
            if not _IS_WINDOWS or attempt == _REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(_INITIAL_RETRY_DELAY * (attempt + 1))
    raise AssertionError('unreachable')


def atomic_replace(source: str | PathLike[str], destination: str | PathLike[str]) -> None:
    """Atomically replace the destination, retrying transient Windows locks.

    Antivirus scanners, indexers and preview handlers can briefly open freshly
    written files without delete sharing. Windows then reports access denied or
    sharing violation for an otherwise valid os.replace. Retry only those
    Windows-specific transient errors; all other failures remain immediate.
    """
    delay = _INITIAL_RETRY_DELAY
    for attempt in range(_REPLACE_ATTEMPTS):
        try:
            os.replace(source, destination)
            if attempt:
                logger.debug('Atomic replace succeeded after %d retries: %s', attempt, destination)
            return
        except OSError as exc:
            winerror = getattr(exc, 'winerror', None)
            transient = _IS_WINDOWS and winerror in _TRANSIENT_WINDOWS_ERRORS
            if not transient or attempt == _REPLACE_ATTEMPTS - 1:
                logger.debug('Atomic replace failed: %s -> %s', source, destination, exc_info=True)
                raise
            logger.debug(
                'Atomic replace blocked by Windows (WinError %s), retry %d/%d in %.0f ms: %s',
                winerror,
                attempt + 1,
                _REPLACE_ATTEMPTS - 1,
                delay * 1000,
                destination,
            )
            time.sleep(delay)
            delay = min(delay * 2, _MAX_RETRY_DELAY)


def user_data_dir() -> Path:
    """The private folder where the operating system expects antenati to keep its data. It may not exist yet.

    ANTENATI_DATA_DIR chooses another one."""
    if chosen := os.environ.get('ANTENATI_DATA_DIR'):
        return Path(chosen)
    if _IS_WINDOWS:
        base = os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local'
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share'
    return Path(base) / 'antenati'
