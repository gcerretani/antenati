# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check whether a newer release is published on GitHub.

This only reads the public release list: nothing is downloaded or installed.
The request is deliberately independent from the portal session, so neither
the portal ``Referer`` nor its retry policy applies here.
"""

from __future__ import annotations

import logging
import os
import queue
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass

import requests

from antenati import __version__

logger = logging.getLogger(__name__)

LATEST_RELEASE_API = 'https://api.github.com/repos/gcerretani/antenati/releases/latest'
RELEASE_PAGE = 'https://github.com/gcerretani/antenati/releases/tag/v{version}'
DISABLE_ENV = 'ANTENATI_NO_UPDATE_CHECK'
TIMEOUT: tuple[float, float] = (5.0, 10.0)

_RELEASE_RE = re.compile(r'\d+(?:\.\d+)*')


class UpdateCheckError(Exception):
    """The latest release could not be determined."""


@dataclass(frozen=True)
class LatestRelease:
    version: str
    newer: bool

    @property
    def url(self) -> str:
        return RELEASE_PAGE.format(version=self.version)


def _parse(version: str) -> tuple[int, ...] | None:
    """Return a comparable key, or ``None`` for development and local builds."""
    if not _RELEASE_RE.fullmatch(version):
        return None
    parts = [int(part) for part in version.split('.')]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def automatic_check_enabled(current: str = __version__) -> bool:
    """Development builds and users who opted out are never checked at startup."""
    return not os.environ.get(DISABLE_ENV) and _parse(current) is not None


def fetch_latest_release(current: str = __version__) -> LatestRelease:
    """Ask GitHub for the latest stable release (drafts and pre-releases are excluded by the API)."""
    try:
        reply = requests.get(
            LATEST_RELEASE_API,
            headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'antenati'},
            timeout=TIMEOUT,
        )
        reply.raise_for_status()
        payload = reply.json()
    except (requests.RequestException, ValueError) as exc:
        raise UpdateCheckError(f'cannot read the latest release: {exc}') from exc

    tag = payload.get('tag_name') if isinstance(payload, dict) else None
    version = tag.removeprefix('v') if isinstance(tag, str) else ''
    latest = _parse(version)
    if latest is None:
        raise UpdateCheckError(f'unexpected release tag {tag!r}')
    installed = _parse(current)
    logger.debug('Latest release %s, installed %s', version, current)
    return LatestRelease(version=version, newer=installed is not None and latest > installed)


class UpdateChecker:
    """Run one check at a time in the background and publish its outcome (``None`` on failure)."""

    def __init__(self, fetch: Callable[[], LatestRelease] = fetch_latest_release) -> None:
        self._fetch = fetch
        self.events: queue.Queue[LatestRelease | None] = queue.Queue()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name='antenati-updates', daemon=True)
        self._thread.start()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        release: LatestRelease | None = None
        try:
            release = self._fetch()
        except UpdateCheckError as exc:
            logger.info('Update check failed: %s', exc)
        except Exception:
            logger.exception('Unexpected error while checking for updates')
        self.events.put(release)
