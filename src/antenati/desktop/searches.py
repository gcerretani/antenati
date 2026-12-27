# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The surname search that runs in the background: its plan, its progress, and what it leaves in the library."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from antenati import library
from antenati.cli_json import error_code
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.search import PageResult, Report, clean_surnames, keys, load_pages, locate, parse_reader, search, select_pages
from antenati.search import cli_tools as tools
from antenati.search.export import finding_payload, report_payload
from antenati.search.pages import Page
from antenati.search.recipes import Reader


class Searches:
    """One search at a time. `job` is the state that the page shows, updated from another thread."""

    def __init__(self) -> None:
        self.job: dict[str, Any] | None = None
        self.keys: dict[str, str] = {}  # API keys the user did not want to save: only for this session
        self._lock = threading.Lock()
        self._cancel = threading.Event()

    def key(self, reader: Reader) -> str | None:
        found = (self.keys[reader.service], 'session') if reader.service in self.keys else keys.find(reader.service)
        return found[0] if found else None

    def key_source(self, service: str) -> str | None:
        """Where the key of a service comes from: ``session``, ``environment`` or ``saved``."""
        if service in self.keys:
            return 'session'
        return found[1] if (found := keys.find(service)) else None

    def _selected(self, register: str, surnames: list[str], reader: str, pages: str, quick: bool) -> tuple[Path, list[str], Reader, list[Page], int]:
        """Only the pages that this reader has not read yet for these surnames: what is known is not sent again."""
        folder = library.folder_of(register)
        if not folder.is_dir():
            raise InputError('folder_missing', f'The folder {folder} does not exist.')
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        selected = load_pages(folder)
        if pages.strip():
            selected = select_pages(selected, pages)
        known = library.already_read(folder, chosen.name, wanted, quick=quick)
        new = [p for p in selected if p.path.name not in known]
        return folder, wanted, chosen, new, len(selected) - len(new)

    def plan(self, register: str, surnames: list[str], reader: str, pages: str = '', quick: bool = False, highlight: bool = True) -> dict[str, Any]:
        """Who would receive how many pages, and what it may cost. Nothing is sent."""
        _folder, wanted, chosen, selected, already_read = self._selected(register, surnames, reader, pages, quick)
        recipe = chosen.recipe
        return {
            'surnames': wanted,
            'pages': len(selected),
            'already_read': already_read,
            'recipient': chosen.recipient,
            'subscription': chosen.uses_account and not chosen.billed_to,
            'billed_to': chosen.billed_to,
            'spending_limit': chosen.spending_limit,
            'pause_at': tools.quota_limit(),
            'usd_search': None if recipe.usd_per_page is None else recipe.usd_per_page * len(selected),
            'usd_per_flagged_page': recipe.usd_per_flagged_page(quick=quick, locate=highlight),
            'measured': recipe.measured,
            'needs_key': bool(chosen.key_variable) and not self.key(chosen),
        }

    def start(
        self, register: str, surnames: list[str], reader: str, pages: str = '', max_cost: float = 0.50, quick: bool = False, highlight: bool = True
    ) -> None:
        """Only called after the user saw the plan and agreed."""
        folder, wanted, chosen, selected, _already_read = self._selected(register, surnames, reader, pages, quick)
        if not selected:
            raise InputError('all_read', 'These pages were already read for these surnames.')
        key = self.key(chosen)
        if chosen.key_variable and not key:
            raise InputError('missing_key', 'The API key is missing.')
        engine = chosen.engine(key, cache=user_data_dir() / 'search')
        with self._lock:
            if self.job and self.job['state'] == 'running':
                raise InputError('busy', 'A search is already in progress')
            self._cancel = cancel = threading.Event()
            job: dict[str, Any] = {
                'state': 'running', 'register': register, 'service': chosen.service, 'done': 0, 'total': len(selected), 'found': 0,
                'cost_usd': 0.0, 'started': time.time(), 'stopping': False, 'error': None, 'result': None,
                'request': {'surnames': wanted, 'reader': chosen.name, 'pages': pages, 'quick': quick},
            }  # fmt: skip
            self.job = job
        library.begin_search(folder, chosen.name, wanted, [p.path.name for p in selected], quick=quick)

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
                job.update(error={'code': error_code(e), 'message': str(e)}, state='failed')

        threading.Thread(target=run, daemon=True, name='antenati-search').start()

    def cancel(self) -> None:
        if self.job:
            self.job['stopping'] = True
        self._cancel.set()

    def locate(self, register: str, id: str) -> bool:
        """Ask where the names of one page are written. The page goes only to a service that has already read it."""
        folder = library.folder_of(register)
        findings = library.results(folder)['findings']
        if (wanted := next((f for f in findings if f['id'] == id), None)) is None:
            raise InputError('unknown_id', f'no such result: {id}')
        readers = [parse_reader(name) for name in wanted['read_by']]
        reader = next((r for r in readers if not r.key_variable or self.key(r)), None)
        if reader is None:
            raise InputError('missing_key', 'The API key is missing.')
        page = next((p for p in load_pages(folder) if p.path.name == Path(wanted['path']).name), None)
        if page is None:
            raise InputError('no_images', f'{wanted["path"]} is no longer there.')
        names = [(f['surname'], f['written_as']) for f in findings if f['page'] == wanted['page'] and reader.name in f['read_by']]
        engine = reader.engine(self.key(reader), cache=user_data_dir() / 'search', wait=False)
        places = locate(page, names, engine, reader.recipe)
        library.save_places(folder, reader.name, page.path.name, places)
        return bool(places.get(wanted['surname']))

    def state(self) -> dict[str, Any] | None:
        """The job, and until when it waits for the quota of a subscription."""
        job = self.job
        if job and job['state'] == 'running' and job['service'] in ('claude', 'codex'):
            wait = tools.quota_wait(job['service'])
            return {**job, 'waiting_until': time.time() + wait if wait > 0 else None}
        return job
