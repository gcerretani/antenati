# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The download that runs in the background while the window stays usable."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

from antenati import iiif, library
from antenati.desktop.queue import Queue, Task
from antenati.download_worker import Cancelled, Destination, Done, DownloadParams, DownloadWorker, Failed, Progress, Tick
from antenati.downloader import DEFAULT_N_THREADS, Downloader
from antenati.errors import ManifestError
from antenati.formatting import metadata_rows
from antenati.output import ExistingPolicy


class Downloads(Queue):
    def __init__(self) -> None:
        super().__init__()
        self._worker = DownloadWorker()

    def preview(self, url: str) -> dict[str, Any]:
        """What is behind an address of the portal, and whether it is already here. No image is downloaded."""
        downloader = Downloader(url.strip(), 0, None).load()
        metadata = dict(metadata_rows(downloader.manifest))
        with suppress(ManifestError):
            metadata['name'] = iiif.register_title(downloader.manifest)
        return {
            'title': metadata.pop('name', downloader.dirname.name),
            'pages': downloader.gallery_length,
            'metadata': [{'label': label, 'value': value} for label, value in metadata.items()],
            'here': [{k: r[k] for k in ('id', 'title', 'pages', 'total', 'folder')} for r in library.downloaded_from(downloader.manifest_url)],
        }

    def start(self, url: str, folder: str, size: int = 0, first: int = 1, last: int | None = None, descriptive_names: bool = False, title: str = '') -> None:
        """Download into a new folder inside `folder`. `first` and `last` count from 1 and are both included."""
        self._add(title, None, url.strip(), size, first - 1, last, descriptive_names, output_base_dir=folder, automatic_output=True)

    def complete(self, register: str) -> None:
        """Download what is missing of a register, where it is or where it was."""
        origin = library.origin(register)
        title = library.describe(register)['title']
        self._add(title, register, origin['url'], origin['size'] or 0, 0, None, bool(origin['descriptive_names']), output_dir=origin['folder'])

    def _add(
        self, title: str, register: str | None, url: str, size: int, first: int, last: int | None, descriptive_names: bool,
        *, output_dir: str | None = None, output_base_dir: str | None = None, automatic_output: bool = False,
    ) -> None:  # fmt: skip
        """Files already there are verified and kept."""
        params = DownloadParams(
            url=url, size=size, first=first, last=last, n_workers=DEFAULT_N_THREADS,
            descriptive_names=descriptive_names, existing_policy=ExistingPolicy.RESUME, dry_run=False,
            output_dir=output_dir, output_base_dir=output_base_dir, automatic_output=automatic_output,
        )  # fmt: skip
        self.add(Task(title, lambda job: self._download(params, job), register, None, {'failed': 0}))

    def _download(self, params: DownloadParams, job: dict[str, Any]) -> str:
        if job['stopping']:
            return 'cancelled'
        self._worker.start(params)
        if job['stopping']:  # `start` forgets a request to stop that came just before it
            self._worker.cancel()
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
                job['error'] = {'code': event.code, 'message': event.message}
                return 'failed'
            elif isinstance(event, (Done, Cancelled)):
                report = event.report
                if folder and (report.completed or report.skipped):
                    job['register'] = library.register_id(folder)
                job['failed'] = len(report.failed)
                return 'cancelled' if isinstance(event, Cancelled) else 'done'

    def cancel(self) -> None:
        super().cancel()
        self._worker.cancel()

    def finish(self, timeout: float) -> None:
        """Wait until what was already downloaded is written down, so that it can be continued another time."""
        self._worker.join(timeout)
        super().finish(1)
