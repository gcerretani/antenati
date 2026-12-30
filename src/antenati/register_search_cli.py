# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""``antenati register search``: the same surnames in many registers of the list, with one consent and one spending limit."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Annotated, Any

import typer
from slugify import slugify

from antenati import cli_ui, library, search_ui
from antenati.cli import OutputFormat, _configure_logging, _is_interactive_terminal
from antenati.cli_common import ArchiveOption, FormatOption, NeverOption, PlaceOption, emit, fail
from antenati.cli_json import CREDIT, error_code
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.i18n import _
from antenati.search import CANCELLED, DEFAULT_SERVICE, Report, clean_surnames, load_pages, parse_reader, search
from antenati.search.export import report_payload
from antenati.search.pages import Page, page_ranges
from antenati.search_run import (
    DEFAULT_MAX_COST,
    DEFAULT_WORKERS,
    DryRunOption,
    KeyEnvOption,
    LocateOption,
    MaxCostOption,
    ProgressOption,
    QuickOption,
    ReaderOption,
    VerboseOption,
    WaitOption,
    WorkersOption,
    YesOption,
    api_key,
    ctrl_c,
    json_progress,
    remember,
)


def register(app: typer.Typer) -> None:
    app.command('search', help=_('Search surnames in all the registers of the list, or in some of them, one after the other'))(search_command)


def _to_read(rows: list[dict[str, Any]], reader: str, wanted: list[str], quick: bool) -> tuple[list[tuple[dict[str, Any], list[Page]]], list[dict[str, Any]]]:
    """The pages that this reader has not read yet for these surnames, for each register that has some; and the registers that cannot be read."""
    out, unreadable = [], []
    for row in rows:
        folder = Path(row['folder'])
        try:
            if not (pages := load_pages(folder)):
                raise InputError('no_images', _('There are no images in {folder}.', folder=folder))
            known = library.already_read(folder, reader, wanted, quick=quick)
        except (OSError, ValueError) as e:  # one register must not stop all the others
            unreadable.append({'id': row['id'], 'title': row['title'], 'directory': row['folder'], 'error': {'code': error_code(e), 'message': str(e)}})
            continue
        if new := [p for p in pages if p.path.name not in known]:
            out.append((row, new))
    return out, unreadable


def _interrupted(row: dict[str, Any], reader: str, wanted: list[str]) -> bool:
    """The same search was begun in this register, and did not reach the end."""
    if not row['exists']:
        return False
    try:
        requests = library.results(Path(row['folder']))['unfinished']
    except (OSError, ValueError):
        return False
    return any(r['reader'] == reader and {slugify(s) for s in r['surnames']} == {slugify(s) for s in wanted} for r in requests)


def search_command(
    surnames: Annotated[list[str], typer.Argument(help=_('Surnames to search for; quote those with a space, such as "De Luca"'))],
    archive: ArchiveOption = None,
    place: PlaceOption = None,
    never_searched: NeverOption = False,
    reader_name: ReaderOption = DEFAULT_SERVICE,
    quick: QuickOption = False,
    locate: LocateOption = False,
    max_cost: MaxCostOption = DEFAULT_MAX_COST,
    key_env: KeyEnvOption = None,
    dry_run: DryRunOption = False,
    yes: YesOption = False,
    workers: WorkersOption = DEFAULT_WORKERS,
    wait: WaitOption = True,
    show_progress: ProgressOption = False,
    output_format: FormatOption = OutputFormat.TEXT,
    verbose: VerboseOption = 0,
) -> None:
    """Pages already read are skipped, so the same command continues what was interrupted. ``max_cost`` is for all the registers."""
    _configure_logging(verbose)
    json_mode = output_format is OutputFormat.JSON
    may_ask = _is_interactive_terminal() and not json_mode
    cancel = threading.Event()
    done: list[dict[str, Any]] = []
    reports: list[Report] = []
    stopped = error = None
    complete = True
    try:
        if quick and locate:
            raise InputError('bad_options', _('--quick and --locate cannot be used together: a quick search does not read the flagged pages again.'))
        wanted, reader = clean_surnames(surnames), parse_reader(reader_name)
        rows = library.matching(archive, place)
        if never_searched:
            rows = [r for r in rows if library.ONLY['never_searched'](r) or _interrupted(r, reader.name, wanted)]
        if not rows:
            raise InputError('no_registers', _('No register matches.'), 'antenati register list')
        todo, unreadable = _to_read([r for r in rows if r['exists']], reader.name, wanted, quick)
        complete = not unreadable
        count = sum(len(pages) for _row, pages in todo)
        missing = [r['folder'] for r in rows if not r['exists']]
        plan = {
            'surnames': wanted,
            'reader': reader.name,
            'recipient': reader.recipient,
            'subscription': reader.uses_account and not reader.billed_to,
            'pages': count,
            'usd_search': None if reader.recipe.usd_per_page is None else round(reader.recipe.usd_per_page * count, 6),
            'usd_per_flagged_page': reader.recipe.usd_per_flagged_page(quick=quick, locate=locate),
            'registers': [{'id': r['id'], 'title': r['title'], 'directory': r['folder'], 'pages': page_ranges(p.number for p in pages)} for r, pages in todo],
            'folders_missing': missing,
            'unreadable': unreadable,
        }
        if not json_mode:
            known = len(rows) - len(todo) - len(missing) - len(unreadable)
            search_ui.render_many([(r['title'], len(pages)) for r, pages in todo], known, len(missing), [r['title'] for r in unreadable])
            if count:
                search_ui.render_plan(reader, wanted, count, max_cost, quick=quick, locate=locate)
        if dry_run or not count:
            if json_mode:
                emit('register search', {'plan': plan, 'registers': [], 'complete': complete and not count, 'stopped': None, 'cost_usd': 0.0})
            return
        if not yes:
            if not may_ask:
                raise InputError(
                    'confirmation_required',
                    _('Add --yes to send the pages without being asked for confirmation.'),
                    '--dry-run shows recipient, pages and cost',
                )
            if not typer.confirm(_('Continue?'), default=False):
                raise typer.Exit(code=1)
        engine = reader.engine(api_key(reader, key_env, may_ask=may_ask), cache=user_data_dir() / 'search', wait=wait)
        left = max_cost
        for row, pages in todo:
            library.begin_search(Path(row['folder']), reader.name, wanted, [p.path.name for p in pages], quick=quick)
        with ctrl_c(cancel, as_json=json_mode and show_progress):
            for row, pages in todo:
                folder = Path(row['folder'])
                if not json_mode:
                    cli_ui.console.rule(row['title'], align='left')
                progress = (
                    json_progress(len(pages), register=row['id']) if json_mode and show_progress else search_ui.progress(len(pages), enabled=not json_mode)
                )
                with progress as on_page:
                    report = search(
                        pages, wanted, engine, reader.recipe,
                        quick=quick, locate=locate, max_cost=left, workers=workers, cancel=cancel, on_page=on_page,
                    )  # fmt: skip
                payload = report_payload(folder, reader, report, locate=locate)
                remember(folder, reader, report, payload)
                reports.append(report)
                done.append({'id': row['id'], 'title': row['title'], 'directory': row['folder'], **payload['result']})
                left = max(0.0, left - report.cost)
                complete = complete and report.complete
                if not json_mode:
                    search_ui.render_report(payload['result'], len(report.pages), quick=quick)
                if report.stopped:
                    stopped = report.stopped
                    break
    except (KeyboardInterrupt, typer.Abort):
        fail(InputError(CANCELLED, _('Cancelled by user.')), output_format, 130)
    except (OSError, ValueError) as exc:
        if not (done and json_mode):
            fail(exc, output_format)
        error = {'code': error_code(exc), 'message': str(exc)}  # what was already paid for must be told as well
    if json_mode:
        reason = done[-1]['stopped'] if stopped else None
        emit(
            'register search',
            {
                'plan': plan,
                'registers': done,
                'complete': complete and not stopped and not error,
                'stopped': reason,
                'cost_usd': round(sum(r.cost for r in reports), 6),
                **({'error': error} if error else {}),
            },
            **({'credit': CREDIT} if any(r.useful for r in reports) else {}),
        )
    elif may_ask and not yes:
        search_ui.render_support(max(reports, key=lambda r: sum(len(p.findings) for p in r.pages)))
    if stopped == CANCELLED:
        raise typer.Exit(code=130)
    if stopped or error or not complete:
        raise typer.Exit(code=1)
