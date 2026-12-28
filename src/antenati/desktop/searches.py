# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The surname search that runs in the background: its plan, its progress, and what it leaves in the library."""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from antenati import library
from antenati.cli_json import error_code
from antenati.desktop.queue import Queue, Task
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.search import PageResult, Report, clean_surnames, keys, load_pages, locate, parse_reader, search, select_pages
from antenati.search import cli_tools as tools
from antenati.search.export import finding_payload, report_payload
from antenati.search.pages import Page
from antenati.search.recipes import Reader

KEPT_PLANS = 20  # the page asks for a new one at every change; the last ones are enough


@dataclass
class Plan:
    """What the user is shown before anything is sent: `approved` has the files of each register."""

    reader: Reader
    request: dict[str, Any]
    approved: dict[str, list[str]]
    locating: bool


class Searches(Queue):
    def __init__(self) -> None:
        super().__init__()
        self.keys: dict[str, str] = {}  # API keys the user did not want to save: only for this session
        self._cancel = threading.Event()
        self._plans: dict[str, Plan] = {}

    def key(self, reader: Reader) -> str | None:
        found = (self.keys[reader.service], 'session') if reader.service in self.keys else keys.find(reader.service)
        return found[0] if found else None

    def key_source(self, service: str) -> str | None:
        """Where the key of a service comes from: ``session``, ``environment`` or ``saved``."""
        if service in self.keys:
            return 'session'
        return found[1] if (found := keys.find(service)) else None

    def _unread(self, register: str, surnames: list[str], reader: Reader, pages: str, quick: bool) -> tuple[list[Page], int]:
        """The pages that this reader has not read yet for these surnames, and how many it has: what is known is not sent again."""
        folder = library.folder_of(register)
        if not folder.is_dir():
            raise InputError('folder_missing', f'The folder {folder} does not exist.')
        if not (selected := load_pages(folder)):
            raise InputError('no_images', f'There are no images in {folder}.')
        if pages.strip():
            selected = select_pages(selected, pages)
        known = library.already_read(folder, reader.name, surnames, quick=quick)
        new = [p for p in selected if p.path.name not in known]
        return new, len(selected) - len(new)

    def plan(self, registers: list[str], surnames: list[str], reader: str, pages: str = '', quick: bool = False, highlight: bool = True) -> dict[str, Any]:
        """Who would receive how many pages, and what it may cost. Nothing is sent: `start` does it, with the `id` of this plan."""
        wanted, chosen = clean_surnames(surnames), parse_reader(reader)
        if len(registers) > 1 and pages.strip():
            raise InputError('bad_pages', 'pages can be chosen only in one register')
        approved, already_read, problems = {}, 0, []
        for register in registers:
            try:
                new, known = self._unread(register, wanted, chosen, pages, quick)
            except (InputError, OSError) as e:  # among many registers, one that cannot be read must not stop the others
                if len(registers) == 1:
                    raise
                problems.append(error_code(e))
                continue
            already_read += known
            if new:
                approved[register] = [p.path.name for p in new]
        count, recipe, plan_id = sum(map(len, approved.values())), chosen.recipe, uuid.uuid4().hex
        request = {'surnames': wanted, 'reader': chosen.name, 'pages': pages, 'quick': quick}
        self._plans = {**dict(list(self._plans.items())[-KEPT_PLANS:]), plan_id: Plan(chosen, request, approved, highlight and not quick)}
        return {
            'id': plan_id,
            'surnames': wanted,
            'registers': len(approved),
            'left_out': problems.count('folder_missing'),
            'unreadable': len(problems) - problems.count('folder_missing'),
            'pages': count,
            'already_read': already_read,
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

    def start(self, plan: str, max_cost: float = 0.50) -> None:
        """Send what the user saw in a plan and agreed to, and nothing else. `max_cost` is for all its registers together."""
        if (agreed := self._plans.get(plan)) is None:
            raise InputError('old_plan', 'this plan is no longer valid')
        if not agreed.approved:
            raise InputError('all_read', 'These pages were already read for these surnames.')
        if agreed.reader.key_variable and not self.key(agreed.reader):
            raise InputError('missing_key', 'The API key is missing.')
        del self._plans[plan]  # one consent, one search
        budget, tasks = {'left': max_cost}, []
        for register, files in agreed.approved.items():  # all remembered now: if the app is closed, each register tells that its search is not finished
            library.begin_search(library.folder_of(register), agreed.reader.name, agreed.request['surnames'], files, quick=agreed.request['quick'])

            def work(job: dict[str, Any], register: str = register) -> str:
                return self._search(job, register, plan, agreed, budget)

            shown = {'service': agreed.reader.service, 'total': len(files), 'found': 0, 'cost_usd': 0.0, 'result': None, 'request': agreed.request}
            tasks.append(Task(library.describe(register)['title'], work, register, plan, shown))
        self.add(*tasks)

    def _search(self, job: dict[str, Any], register: str, plan: str, agreed: Plan, budget: dict[str, float]) -> str:
        folder, reader, wanted, quick = library.folder_of(register), agreed.reader, agreed.request['surnames'], agreed.request['quick']
        # Another search in the queue may have read some of the pages; those that arrived later were not agreed to.
        unread, _known = self._unread(register, wanted, reader, '', quick)
        selected = [p for p in unread if p.path.name in set(agreed.approved[register])]
        job['total'] = len(selected)
        self._cancel = cancel = threading.Event()
        if job['stopping']:
            cancel.set()

        def on_page(result: PageResult, report: Report) -> None:
            job.update(done=len(report.pages), cost_usd=report.cost)
            findings = [finding_payload(result, f) for f in result.findings]
            if result.complete:  # saved at once, so the first results can be looked at while the others arrive
                library.save_search(folder, reader.name, wanted, findings, [result.page.path.name])
            job['found'] += len(findings)

        try:
            report = search(
                selected, wanted, reader.engine(self.key(reader), cache=user_data_dir() / 'search'), reader.recipe,
                quick=quick, locate=agreed.locating, max_cost=budget['left'], cancel=cancel, on_page=on_page,
            )  # fmt: skip
            job['cost_usd'] = report.cost
            result = report_payload(folder, reader, report)['result']
            library.save_search(folder, reader.name, wanted, result['findings'], [p.page.path.name for p in report.pages if p.complete])
        except OSError:  # what is read cannot be kept: paying for the other registers would be useless
            self.drop_waiting(plan)
            raise
        finally:
            budget['left'] = max(0.0, budget['left'] - job['cost_usd'])
        if report.stopped:
            self.drop_waiting(plan)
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
