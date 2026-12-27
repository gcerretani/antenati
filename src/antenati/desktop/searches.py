# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The surname search that runs in the background: its plan, its progress, and what it leaves in the library."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from antenati import library
from antenati.desktop.queue import Queue, Task
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.search import PageResult, Report, clean_surnames, keys, load_pages, locate, parse_reader, search, select_pages
from antenati.search import cli_tools as tools
from antenati.search.export import finding_payload, report_payload
from antenati.search.pages import Page
from antenati.search.recipes import Reader


class Searches(Queue):
    def __init__(self) -> None:
        super().__init__()
        self.keys: dict[str, str] = {}  # API keys the user did not want to save: only for this session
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

    def _each(self, registers: list[str], surnames: list[str], reader: str, pages: str, quick: bool) -> list[tuple[str, Path, list[Page], int]]:
        """What is to be sent of each register. If there are many, those whose folder is missing are left out."""
        if len(registers) > 1 and pages.strip():
            raise InputError('bad_pages', 'pages can be chosen only in one register')
        out = []
        for register in registers:
            try:
                folder, _wanted, _chosen, new, known = self._selected(register, surnames, reader, pages, quick)
            except InputError:
                if len(registers) == 1:
                    raise
                continue
            out.append((register, folder, new, known))
        if not out:
            raise InputError('folder_missing', 'The folders of these registers do not exist.')
        return out

    def plan(self, registers: list[str], surnames: list[str], reader: str, pages: str = '', quick: bool = False, highlight: bool = True) -> dict[str, Any]:
        """Who would receive how many pages, and what it may cost. Nothing is sent."""
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        each = self._each(registers, surnames, reader, pages, quick)
        count, recipe = sum(len(new) for _r, _f, new, _k in each), chosen.recipe
        return {
            'surnames': wanted,
            'registers': sum(bool(new) for _r, _f, new, _k in each),
            'left_out': len(registers) - len(each),
            'pages': count,
            'already_read': sum(known for *_, known in each),
            'recipient': chosen.recipient,
            'subscription': chosen.uses_account and not chosen.billed_to,
            'billed_to': chosen.billed_to,
            'spending_limit': chosen.spending_limit,
            'pause_at': tools.quota_limit(),
            'usd_search': None if recipe.usd_per_page is None else recipe.usd_per_page * count,
            'usd_per_flagged_page': recipe.usd_per_flagged_page(quick=quick, locate=highlight),
            'measured': recipe.measured,
            'needs_key': bool(chosen.key_variable) and not self.key(chosen),
        }

    def start(
        self, registers: list[str], surnames: list[str], reader: str, pages: str = '', max_cost: float = 0.50, quick: bool = False, highlight: bool = True
    ) -> None:
        """Only called after the user saw the plan and agreed. `max_cost` is for all the registers together."""
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        each = [(register, folder, new) for register, folder, new, _known in self._each(registers, surnames, reader, pages, quick) if new]
        if not each:
            raise InputError('all_read', 'These pages were already read for these surnames.')
        if chosen.key_variable and not self.key(chosen):
            raise InputError('missing_key', 'The API key is missing.')
        request = {'surnames': wanted, 'reader': chosen.name, 'pages': pages, 'quick': quick}
        budget = {'left': max_cost}
        tasks = []
        for register, folder, new in each:  # all remembered now: if the app is closed, each register tells that its search is not finished
            library.begin_search(folder, chosen.name, wanted, [p.path.name for p in new], quick=quick)

            def work(job: dict[str, Any], register: str = register) -> str:
                return self._search(job, register, chosen, request, budget, highlight and not quick)

            shown = {'service': chosen.service, 'total': len(new), 'found': 0, 'cost_usd': 0.0, 'result': None, 'request': request}
            tasks.append(Task(library.describe(register)['title'], work, register, shown))
        self.add(*tasks)

    def _search(self, job: dict[str, Any], register: str, chosen: Reader, request: dict[str, Any], budget: dict[str, float], locating: bool) -> str:
        wanted, quick = request['surnames'], request['quick']
        # Chosen again now: another search in the queue may have read some of these pages.
        folder, _wanted, _chosen, selected, _known = self._selected(register, wanted, chosen.name, request['pages'], quick)
        job['total'] = len(selected)
        self._cancel = cancel = threading.Event()
        if job['stopping']:
            cancel.set()

        def on_page(result: PageResult, report: Report) -> None:
            findings = [finding_payload(result, f) for f in result.findings]
            if result.complete:  # saved at once, so the first results can be looked at while the others arrive
                library.save_search(folder, chosen.name, wanted, findings, [result.page.path.name])
            job.update(done=len(report.pages), cost_usd=report.cost, found=job['found'] + len(findings))

        try:
            report = search(
                selected, wanted, chosen.engine(self.key(chosen), cache=user_data_dir() / 'search'), chosen.recipe,
                quick=quick, locate=locating, max_cost=budget['left'], cancel=cancel, on_page=on_page,
            )  # fmt: skip
        except Exception:
            self.drop_waiting()  # the others would fail in the same way
            raise
        budget['left'] = max(0.0, budget['left'] - report.cost)
        if report.stopped:
            self.drop_waiting()
        result = report_payload(folder, chosen, report)['result']
        library.save_search(folder, chosen.name, wanted, result['findings'], [p.page.path.name for p in report.pages if p.complete])
        kept = ('complete', 'stopped', 'cost_usd', 'cost_known', 'never_seen', 'requests')
        errors = [p['error'] for p in result['unread'] if p['error']]
        job['result'] = {
            **{k: result[k] for k in kept},
            **{s: sum(f['status'] == s for f in result['findings']) for s in ('confirmed', 'similar', 'to_check')},
            'unread': len(result['unread']),
            'reason': errors[0] if errors else None,
            'seconds': round(time.time() - job['started']),
        }
        return 'done'

    def cancel(self) -> None:
        super().cancel()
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
        job = super().state()
        if job and job['state'] == 'running' and job['service'] in ('claude', 'codex'):
            wait = tools.quota_wait(job['service'])
            return {**job, 'waiting_until': time.time() + wait if wait > 0 else None}
        return job
