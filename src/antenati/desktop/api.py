# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything the page of the desktop app can ask for.

Each method marked with `action` answers ``POST /api/NAME`` with plain data. It only passes the request on: what antenati can
do is in the library and in the search engine, shared with the command line, and what runs in the background is in
`downloads` and `searches`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar
from urllib.parse import urlsplit

from antenati import __support__, __version__, library
from antenati.desktop import settings
from antenati.desktop.downloads import Downloads
from antenati.desktop.searches import Searches
from antenati.errors import InputError
from antenati.search import load_pages
from antenati.search.catalogue import list_models
from antenati.search.export import save
from antenati.search.readiness import check
from antenati.search.recipes import SERVICE_NAMES, Reader, Recipe
from antenati.updates import UpdateChecker, automatic_check_enabled

WEBSITES = ('antenati.cultura.gov.it', 'openrouter.ai', 'code.claude.com', 'developers.openai.com', 'ollama.com')
OWN_PAGES = ('https://github.com/gcerretani/antenati', 'https://gcerretani.github.io/antenati', __support__)

Method = TypeVar('Method', bound=Callable[..., Any])


def action(method: Method) -> Method:
    """The page may call this method; no other can be reached from it."""
    method.is_action = True  # type: ignore[attr-defined]
    return method


class UnknownActionError(Exception):
    pass


class Api:
    def __init__(self) -> None:
        # The window replaces these two with the dialogs of the operating system.
        self.pick_folder: Callable[[], str | None] = lambda: None
        self.pick_file: Callable[[str], str | None] = lambda _name: None
        self.downloads = Downloads()
        self.searches = Searches()
        self._updates = UpdateChecker()
        self._update: dict[str, str] | None = None
        if automatic_check_enabled():
            self._updates.start()

    def call(self, name: str, arguments: dict[str, Any]) -> Any:
        """Raises UnknownActionError for anything that is not an action."""
        if not getattr(getattr(type(self), name, None), 'is_action', False):
            raise UnknownActionError(name)
        return getattr(self, name)(**arguments)

    def close(self) -> None:
        """The window was closed: what was already read is kept, because each answer is saved as it arrives."""
        self.downloads.cancel()
        self.searches.cancel()

    # General state

    @action
    def state(self) -> dict[str, Any]:
        if not self._updates.events.empty() and (release := self._updates.events.get()) and release.newer:
            self._update = {'version': release.version, 'url': release.url}
        limited = [s for s in SERVICE_NAMES if Reader(s, Recipe('')).spending_limit]
        return {
            'version': __version__, 'settings': settings.load(), 'update': self._update, 'services': SERVICE_NAMES, 'limited': limited, 'support': __support__,
        }  # fmt: skip

    @action
    def set_settings(self, **changes: Any) -> dict[str, Any]:
        return settings.update(changes)

    @action
    def jobs(self) -> dict[str, Any]:
        """What runs in the background: the page asks a few times a second."""
        return {'download': self.downloads.job, 'search': self.searches.state()}

    @action
    def open_website(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme != 'https' or not (parts.hostname in WEBSITES or url.startswith(OWN_PAGES)):
            raise InputError('bad_address', 'this address cannot be opened from here')
        webbrowser.open(url)

    # Registers

    @action
    def registers(self) -> list[dict[str, Any]]:
        return library.registers()

    @action
    def choose_folder(self) -> str | None:
        return self.pick_folder()

    @action
    def add_folder(self) -> str | None:
        """Register a folder of images chosen by the user."""
        if (chosen := self.pick_folder()) is None:
            return None
        folder = Path(chosen)
        if not load_pages(folder):
            raise InputError('no_images', f'There are no images in {folder}.')
        library.remember(folder)
        return library.register_id(folder)

    @action
    def register(self, register: str) -> dict[str, Any]:
        folder = library.folder_of(register)
        pages = [{'number': p.number, 'file': p.path.name, 'exists': p.path.is_file()} for p in load_pages(folder)] if folder.is_dir() else []
        described = next(r for r in library.registers() if r['id'] == register)
        return {**described, 'page_list': pages, 'results': library.results(folder)}

    @action
    def open_folder(self, register: str) -> None:
        folder = library.folder_of(register)
        if not folder.is_dir():
            raise InputError('folder_missing', f'The folder {folder} does not exist.')
        if sys.platform == 'win32':
            os.startfile(folder)
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])

    @action
    def mark(self, register: str, id: str, value: str | None) -> dict[str, Any]:
        if value is not None and value not in library.MARKS:
            raise InputError('bad_mark', f'not a mark: {value}')
        return library.mark(library.folder_of(register), [id], value, 'user')[0]

    @action
    def export(self, register: str) -> str | None:
        folder = library.folder_of(register)
        if (chosen := self.pick_file(f'{folder.name}.csv')) is None:
            return None
        path = Path(chosen)
        path = path if path.suffix.lower() in ('.csv', '.json') else path.with_name(path.name + '.csv')
        save(path, {'schema_version': 1, 'operation': 'results', 'source': {'directory': str(folder)}, 'result': library.results(folder)})
        return str(path)

    # Download

    @action
    def preview(self, url: str) -> dict[str, Any]:
        return self.downloads.preview(url)

    @action
    def download(self, **options: Any) -> None:
        self.downloads.start(**options)

    @action
    def cancel_download(self) -> None:
        self.downloads.cancel()

    # Who reads the pages

    @action
    def check(self, service: str) -> dict[str, Any]:
        return check(service, self.searches.keys.get(service))

    @action
    def models(self, service: str) -> list[dict[str, Any]]:
        return [{'name': m.name, 'description': m.description, 'default': m.default} for m in list_models(service)]

    @action
    def set_key(self, service: str, key: str) -> dict[str, Any]:
        if service != 'openrouter':
            raise InputError('unknown_service', f'{service} needs no key')
        self.searches.keys[service] = key.strip()
        return self.check(service)

    # Search

    @action
    def plan(self, **request: Any) -> dict[str, Any]:
        return self.searches.plan(**request)

    @action
    def search(self, **request: Any) -> None:
        self.searches.start(**request)

    @action
    def cancel_search(self) -> None:
        self.searches.cancel()

    @action
    def locate(self, register: str, id: str) -> bool:
        return self.searches.locate(register, id)
