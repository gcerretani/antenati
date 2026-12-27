# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The download that runs in the background while the window stays usable."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from antenati import library
from antenati.download_worker import Cancelled, Destination, Done, DownloadParams, DownloadWorker, Failed, Progress, Tick
from antenati.downloader import DEFAULT_N_THREADS, Downloader
from antenati.errors import InputError
from antenati.formatting import metadata_rows
from antenati.output import ExistingPolicy


class Downloads:
    """One download at a time. `job` is the state that the page shows, updated from another thread."""

    def __init__(self) -> None:
        self.job: dict[str, Any] | None = None
        self._lock = threading.Lock()
        self._worker = DownloadWorker()

    def preview(self, url: str) -> dict[str, Any]:
        downloader = Downloader(url.strip(), 0, None).load()
        return {
            'pages': downloader.gallery_length,
            'metadata': [{'label': label, 'value': value} for label, value in metadata_rows(downloader.manifest)],
            'folder': downloader.dirname.name,
        }

    def start(self, url: str, folder: str, size: int = 0, first: int = 1, last: int | None = None, descriptive_names: bool = False) -> None:
        """`first` and `last` count from 1 and are both included. Files already there are verified and kept."""
        with self._lock:
            if self.job and self.job['state'] == 'running':
                raise InputError('busy', 'A download is already in progress')
            params = DownloadParams(
                url=url.strip(), output_dir=None, size=size, first=first - 1, last=last, n_workers=DEFAULT_N_THREADS,
                descriptive_names=descriptive_names, existing_policy=ExistingPolicy.RESUME, dry_run=False,
                output_base_dir=folder, automatic_output=True,
            )  # fmt: skip
            self._worker.start(params)
            self.job = job = {'state': 'running', 'done': 0, 'total': 0, 'register': None, 'error': None, 'failed': 0}
        threading.Thread(target=self._follow, args=(job,), daemon=True, name='antenati-follow').start()

    def _follow(self, job: dict[str, Any]) -> None:
        folder = None
        while True:
            event = self._worker.events.get()
            if isinstance(event, Destination):
                folder = Path(event.path)
            elif isinstance(event, Progress):
                job['total'] = event.total
            elif isinstance(event, Tick):
                job['done'] = event.completed
            elif isinstance(event, Failed):
                job.update(error=event.message, state='failed')
                return
            elif isinstance(event, (Done, Cancelled)):
                report = event.report
                if folder and (report.completed or report.skipped):
                    job['register'] = library.register_id(folder)
                job['failed'] = len(report.failed)
                job['state'] = 'cancelled' if isinstance(event, Cancelled) else 'done'
                return

    def cancel(self) -> None:
        self._worker.cancel()
