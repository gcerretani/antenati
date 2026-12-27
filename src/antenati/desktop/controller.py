# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the desktop app can do. Each public method answers one request of the page with plain data."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from antenati import __support__, __version__, library
from antenati.downloader import DEFAULT_N_THREADS, Downloader
from antenati.errors import InputError
from antenati.filesystem import atomic_replace, read_shared_text, user_data_dir
from antenati.formatting import metadata_rows
from antenati.gui.worker import Cancelled, Destination, Done, DownloadParams, DownloadWorker, Failed, Progress, Tick
from antenati.output import ExistingPolicy
from antenati.search import PageResult, Report, clean_surnames, load_pages, locate, parse_reader, search, select_pages
from antenati.search import cli_tools as tools
from antenati.search.catalogue import list_models
from antenati.search.export import finding_payload, report_payload, save
from antenati.search.readiness import check
from antenati.search.recipes import SERVICE_NAMES, Reader, Recipe
from antenati.updates import UpdateChecker, automatic_check_enabled

WEBSITES = ('antenati.cultura.gov.it', 'openrouter.ai', 'code.claude.com', 'developers.openai.com', 'ollama.com')
OWN_PAGES = ('https://github.com/gcerretani/antenati', 'https://gcerretani.github.io/antenati', __support__)
DEFAULT_SETTINGS = {
    'service': 'openrouter',
    'download_folder': '',
    'max_cost': 0.50,
    'quick': False,
    'highlight': True,
    'ask_support': True,
    'support_after': '',
}


def _default_download_folder() -> str:
    documents = Path.home() / 'Documents'
    return str((documents if documents.is_dir() else Path.home()) / 'Antenati')


class Controller:
    def __init__(self) -> None:
        self.pick_folder: Callable[[], str | None] = lambda: None
        self.pick_file: Callable[[str], str | None] = lambda _name: None
        self._keys: dict[str, str] = {}  # only for this session: never written anywhere
        self._lock = threading.Lock()
        self._download: dict[str, Any] | None = None
        self._search: dict[str, Any] | None = None
        self._worker = DownloadWorker()
        self._cancel_search = threading.Event()
        self._updates = UpdateChecker()
        self._update: dict[str, str] | None = None
        if automatic_check_enabled():
            self._updates.start()

    # Settings and general state

    def _settings_file(self) -> Path:
        return user_data_dir() / 'settings.json'

    def _settings(self) -> dict[str, Any]:
        try:
            saved = json.loads(read_shared_text(self._settings_file()))
        except (OSError, ValueError):
            saved = {}
        known = {k: v for k, v in saved.items() if k in DEFAULT_SETTINGS and type(v) is type(DEFAULT_SETTINGS[k])} if isinstance(saved, dict) else {}
        settings = {**DEFAULT_SETTINGS, **known}
        settings['download_folder'] = settings['download_folder'] or _default_download_folder()
        return settings

    def state(self) -> dict[str, Any]:
        if not self._updates.events.empty() and (release := self._updates.events.get()) and release.newer:
            self._update = {'version': release.version, 'url': release.url}
        return {
            'version': __version__,
            'settings': self._settings(),
            'update': self._update,
            'services': SERVICE_NAMES,
            'limited': [s for s in SERVICE_NAMES if Reader(s, Recipe('')).spending_limit],
            'support': __support__,
        }

    def set_settings(self, **changes: Any) -> dict[str, Any]:
        if type(changes.get('max_cost')) is int:
            changes['max_cost'] = float(changes['max_cost'])  # JSON does not tell 1.0 from 1
        for key, value in changes.items():
            if key not in DEFAULT_SETTINGS or type(value) is not type(DEFAULT_SETTINGS[key]):
                raise InputError('bad_setting', f'not a setting: {key}')
        settings = {**self._settings(), **changes}
        path = self._settings_file()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
        atomic_replace(temporary, path)
        return settings

    def open_website(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme != 'https' or not (parts.hostname in WEBSITES or url.startswith(OWN_PAGES)):
            raise InputError('bad_address', 'this address cannot be opened from here')
        webbrowser.open(url)

    # Registers

    def registers(self) -> list[dict[str, Any]]:
        return library.registers()

    def choose_folder(self) -> str | None:
        return self.pick_folder()

    def add_folder(self) -> str | None:
        """Register a folder of images chosen by the user."""
        if (chosen := self.pick_folder()) is None:
            return None
        folder = Path(chosen)
        if not load_pages(folder):
            raise InputError('no_images', f'There are no images in {folder}.')
        library.remember(folder)
        return library.register_id(folder)

    def register(self, register: str) -> dict[str, Any]:
        folder = library.folder_of(register)
        pages = [{'number': p.number, 'file': p.path.name, 'exists': p.path.is_file()} for p in load_pages(folder)] if folder.is_dir() else []
        described = next(r for r in library.registers() if r['id'] == register)
        return {**described, 'page_list': pages, 'results': library.results(folder)}

    def open_folder(self, register: str) -> None:
        folder = library.folder_of(register)
        if not folder.is_dir():
            raise InputError('folder_missing', f'The folder {folder} does not exist.')
        if sys.platform == 'win32':
            os.startfile(folder)
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])

    def mark(self, register: str, id: str, value: str | None) -> dict[str, Any]:
        if value is not None and value not in library.MARKS:
            raise InputError('bad_mark', f'not a mark: {value}')
        return library.mark(library.folder_of(register), [id], value, 'user')[0]

    def export(self, register: str) -> str | None:
        folder = library.folder_of(register)
        if (chosen := self.pick_file(f'{folder.name}.csv')) is None:
            return None
        path = Path(chosen)
        path = path if path.suffix.lower() in ('.csv', '.json') else path.with_name(path.name + '.csv')
        save(path, {'schema_version': 1, 'operation': 'results', 'source': {'directory': str(folder)}, 'result': library.results(folder)})
        return str(path)

    # Download

    def preview(self, url: str) -> dict[str, Any]:
        downloader = Downloader(url.strip(), 0, None).load()
        return {
            'pages': downloader.gallery_length,
            'metadata': [{'label': label, 'value': value} for label, value in metadata_rows(downloader.manifest)],
            'folder': downloader.dirname.name,
        }

    def download(self, url: str, folder: str, size: int = 0, first: int = 1, last: int | None = None, descriptive_names: bool = False) -> None:
        """`first` and `last` count from 1 and are both included. Files already there are verified and kept."""
        with self._lock:
            if self._download and self._download['state'] == 'running':
                raise InputError('busy', 'A download is already in progress')
            params = DownloadParams(
                url=url.strip(), output_dir=None, size=size, first=first - 1, last=last, n_workers=DEFAULT_N_THREADS,
                descriptive_names=descriptive_names, existing_policy=ExistingPolicy.RESUME, dry_run=False,
                output_base_dir=folder, automatic_output=True,
            )  # fmt: skip
            self._worker.start(params)
            self._download = job = {'state': 'running', 'done': 0, 'total': 0, 'register': None, 'error': None, 'failed': 0}
        threading.Thread(target=self._follow_download, args=(job,), daemon=True, name='antenati-follow').start()

    def _follow_download(self, job: dict[str, Any]) -> None:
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

    def cancel_download(self) -> None:
        self._worker.cancel()

    # Search

    def check(self, service: str) -> dict[str, Any]:
        return check(service, self._keys.get(service))

    def models(self, service: str) -> list[dict[str, Any]]:
        return [{'name': m.name, 'description': m.description, 'default': m.default} for m in list_models(service)]

    def set_key(self, service: str, key: str) -> dict[str, Any]:
        if service != 'openrouter':
            raise InputError('unknown_service', f'{service} needs no key')
        self._keys[service] = key.strip()
        return self.check(service)

    def _key(self, reader: Reader) -> str | None:
        if not reader.key_variable:
            return None
        return self._keys.get(reader.service) or os.environ.get(reader.key_variable, '').strip() or None

    def plan(self, register: str, surnames: list[str], reader: str, pages: str = '', quick: bool = False, highlight: bool = True) -> dict[str, Any]:
        """Who would receive how many pages, and what it may cost. Nothing is sent."""
        folder = library.folder_of(register)
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        selected = load_pages(folder)
        if pages.strip():
            selected = select_pages(selected, pages)
        known = library.already_read(folder, chosen.name, wanted, quick=quick)
        recipe = chosen.recipe
        return {
            'surnames': wanted,
            'pages': len(selected),
            'already_read': sum(p.path.name in known for p in selected),
            'recipient': chosen.recipient,
            'subscription': chosen.uses_account and not chosen.billed_to,
            'billed_to': chosen.billed_to,
            'spending_limit': chosen.spending_limit,
            'pause_at': tools.quota_limit(),
            'usd_search': None if recipe.usd_per_page is None else recipe.usd_per_page * len(selected),
            'usd_per_flagged_page': recipe.usd_per_flagged_page(quick=quick, locate=highlight),
            'measured': recipe.measured,
            'needs_key': bool(chosen.key_variable) and not self._key(chosen),
        }

    def search(
        self, register: str, surnames: list[str], reader: str, pages: str = '', max_cost: float = 0.50, quick: bool = False, highlight: bool = True
    ) -> None:
        """Only called after the user saw the plan and agreed."""
        folder = library.folder_of(register)
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        selected = load_pages(folder)
        if pages.strip():
            selected = select_pages(selected, pages)
        key = self._key(chosen)
        if chosen.key_variable and not key:
            raise InputError('missing_key', 'The API key is missing.')
        engine = chosen.engine(key, cache=user_data_dir() / 'search')
        with self._lock:
            if self._search and self._search['state'] == 'running':
                raise InputError('busy', 'A search is already in progress')
            self._cancel_search = cancel = threading.Event()
            job: dict[str, Any] = {
                'state': 'running', 'register': register, 'service': chosen.service, 'done': 0, 'total': len(selected), 'found': 0,
                'cost_usd': 0.0, 'started': time.time(), 'stopping': False, 'error': None, 'result': None,
                'request': {'surnames': wanted, 'reader': chosen.name, 'pages': pages, 'quick': quick},
            }  # fmt: skip
            self._search = job

        def on_page(result: PageResult, report: Report) -> None:
            findings = [finding_payload(result, f) for f in result.findings]
            if result.complete:  # saved at once, so the first results can be looked at while the others arrive
                library.save_search(folder, chosen.name, wanted, findings, [result.page.path.name])
            job.update(done=len(report.pages), cost_usd=report.cost, found=job['found'] + len(findings))

        def run() -> None:
            try:
                report = search(
                    selected, wanted, engine, chosen.recipe,
                    quick=quick, locate=highlight and not quick, max_cost=max_cost, cancel=cancel, on_page=on_page,
                )  # fmt: skip
                result = report_payload(folder, chosen, report)['result']
                library.save_search(folder, chosen.name, wanted, result['findings'], [p.page.path.name for p in report.pages if p.complete])
                kept = ('complete', 'stopped', 'cost_usd', 'cost_known', 'never_seen', 'requests')
                counts = {s: sum(f['status'] == s for f in result['findings']) for s in ('confirmed', 'similar', 'to_check')}
                errors = [p['error'] for p in result['unread'] if p['error']]
                job.update(
                    result={
                        **{k: result[k] for k in kept},
                        **counts,
                        'unread': len(result['unread']),
                        'reason': errors[0] if errors else None,
                        'seconds': round(time.time() - job['started']),
                    }
                )
                job['state'] = 'done'
            except Exception as e:
                job.update(error=str(e), state='failed')

        threading.Thread(target=run, daemon=True, name='antenati-search').start()

    def cancel_search(self) -> None:
        if self._search:
            self._search['stopping'] = True
        self._cancel_search.set()

    def locate(self, register: str, id: str) -> bool:
        """Ask where the names of one page are written. The page goes only to a service that has already read it."""
        folder = library.folder_of(register)
        findings = library.results(folder)['findings']
        if (wanted := next((f for f in findings if f['id'] == id), None)) is None:
            raise InputError('unknown_id', f'no such result: {id}')
        readers = [parse_reader(name) for name in wanted['read_by']]
        reader = next((r for r in readers if not r.key_variable or self._key(r)), None)
        if reader is None:
            raise InputError('missing_key', 'The API key is missing.')
        page = next((p for p in load_pages(folder) if p.path.name == Path(wanted['path']).name), None)
        if page is None:
            raise InputError('no_images', f'{wanted["path"]} is no longer there.')
        names = [(f['surname'], f['written_as']) for f in findings if f['page'] == wanted['page'] and reader.name in f['read_by']]
        engine = reader.engine(self._key(reader), cache=user_data_dir() / 'search', wait=False)
        places = locate(page, names, engine, reader.recipe)
        library.save_places(folder, reader.name, page.path.name, places)
        return bool(places.get(wanted['surname']))

    def jobs(self) -> dict[str, Any]:
        running = self._search
        if running and running['state'] == 'running' and running['service'] in ('claude', 'codex'):
            wait = tools.quota_wait(running['service'])
            running = {**running, 'waiting_until': time.time() + wait if wait > 0 else None}
        return {'download': self._download, 'search': running}

    def close(self) -> None:
        """The window was closed: what was already read is kept, because each answer is saved as it arrives."""
        self._worker.cancel()
        self._cancel_search.set()
