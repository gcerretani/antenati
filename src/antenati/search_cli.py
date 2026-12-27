# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The commands that search registers and handle what was found: search, results, mark, list, check, models."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, NoReturn

import typer

from antenati import cli_json, cli_ui, library, search_ui
from antenati.cli import OutputFormat, _configure_logging, _is_interactive_terminal
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.i18n import _
from antenati.search import (
    CANCELLED,
    DEFAULT_SERVICE,
    SERVICE_NAMES,
    PageResult,
    Reader,
    Report,
    clean_surnames,
    load_pages,
    parse_reader,
    search,
    select_pages,
)
from antenati.search.catalogue import list_models
from antenati.search.export import SUFFIXES, base_payload, finding_payload, report_payload, save
from antenati.search.pages import page_ranges
from antenati.search.readiness import check

DEFAULT_MAX_COST = 0.50  # USD
DEFAULT_WORKERS = 4

app = typer.Typer(add_completion=False, rich_markup_mode='rich', context_settings={'help_option_names': ['-h', '--help']})


FormatOption = Annotated[OutputFormat, typer.Option('--format', help=_('Output format: text or machine-readable JSON'))]
FolderArgument = Annotated[Path, typer.Argument(exists=True, file_okay=False, help=_('Folder with the page images'))]


class Status(str, Enum):
    CONFIRMED = 'confirmed'
    SIMILAR = 'similar'
    TO_CHECK = 'to_check'


class Mark(str, Enum):
    YES = 'yes'
    NO = 'no'
    LATER = 'later'
    CLEAR = 'clear'


class Author(str, Enum):
    USER = 'user'
    AGENT = 'agent'


def _fail(exc: Exception, output_format: OutputFormat, code: int = 1) -> NoReturn:
    if output_format is OutputFormat.JSON:
        cli_json.emit_error(cli_json.error_code(exc), str(exc), getattr(exc, 'hint', None))
    else:
        cli_ui.render_error(str(exc))
    raise typer.Exit(code=code) from None


def _emit(operation: str, result: dict[str, Any], **more: Any) -> None:
    cli_json.emit({'schema_version': cli_json.SCHEMA_VERSION, 'operation': operation, **more, 'result': result})


class _JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({'event': 'log', 'level': record.levelname.lower(), 'message': record.getMessage()}, ensure_ascii=False)


@contextmanager
def _json_progress(total: int) -> Iterator[Callable[[PageResult, Report], None]]:
    """One JSON object for each line of stderr, warnings included, so a program can follow a long search."""

    def tell(**event: Any) -> None:
        print(json.dumps(event, ensure_ascii=False), file=sys.stderr, flush=True)

    def on_page(page: PageResult, report: Report) -> None:
        found = [{k: f[k] for k in ('id', 'status')} for f in (finding_payload(page, x) for x in page.findings)]
        tell(event='page', page=page.page.number, done=len(report.pages), total=total, cost_usd=round(report.cost, 6), findings=found, error=page.error)

    handlers = [(h, h.formatter) for h in logging.getLogger().handlers]
    for handler, _old in handlers:
        handler.setFormatter(_JsonLines())
    tell(event='start', total=total)
    try:
        yield on_page
    finally:
        for handler, old in handlers:
            handler.setFormatter(old)


@contextmanager
def _ctrl_c(cancel: threading.Event) -> Iterator[None]:
    """The first Ctrl+C lets the requests already sent, and paid for, come back; the second quits at once."""

    def stop(_signal: int, _frame: object) -> None:
        if cancel.is_set():
            cli_ui.console.show_cursor(True)
            os._exit(130)
        cancel.set()
        cli_ui.error_console.print(_('Stopping: waiting for the pages already sent. Press Ctrl+C again to quit now.'), markup=False)

    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.signal(signal.SIGINT, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def _api_key(reader: Reader, variable: str | None, *, may_ask: bool) -> str | None:
    if variable:
        if not (key := os.environ.get(variable, '').strip()):
            raise InputError('missing_key', _('The environment variable {name} is missing or empty.', name=variable))
        return key
    if not reader.key_variable:
        return None
    if key := os.environ.get(reader.key_variable, '').strip():
        return key
    if not may_ask:
        raise InputError(
            'missing_key',
            _('The API key is missing: put it in the environment variable {name}.', name=reader.key_variable),
            'antenati check shows the services that are ready',
        )
    return typer.prompt(_('API key for {service} (neither shown nor saved)', service=reader.service), hide_input=True, err=True).strip()


def _remember(folder: Path, reader: Reader, report: Report, payload: dict[str, Any]) -> None:
    read = [p.page.path.name for p in report.pages if p.complete]
    if not read and not payload['result']['findings']:
        return
    try:
        library.save_search(folder, reader.name, report.surnames, payload['result']['findings'], read)
    except OSError as exc:
        logging.getLogger(__name__).warning('Cannot keep the results for "antenati results": %s', exc)


@app.command('search', help=_('Search surnames in the pages of a downloaded register, using AI models that read handwriting'))
def search_command(
    folder: FolderArgument,
    surnames: Annotated[list[str], typer.Argument(help=_('Surnames to search for; quote those with a space, such as "De Luca"'))],
    reader_name: Annotated[
        str,
        typer.Option('--with', metavar='SERVICE[:MODEL]', help=_('Who reads the pages: openrouter, claude, codex or ollama, and optionally the model')),
    ] = DEFAULT_SERVICE,
    pages: Annotated[str | None, typer.Option('--pages', help=_('Only these pages, counted from 1, such as 18,40-45'))] = None,
    quick: Annotated[
        bool, typer.Option('--quick', help=_('Only flag the pages to look at, without reading them again: cheaper, nothing is confirmed'))
    ] = False,
    locate: Annotated[bool, typer.Option('--locate', help=_('Also find where the surnames are written on the page, for --format json and the app'))] = False,
    max_cost: Annotated[
        float, typer.Option('--max-cost', min=0, help=_('Stop when this many USD have been spent; subscriptions and local models have no price'))
    ] = DEFAULT_MAX_COST,
    key_env: Annotated[str | None, typer.Option('--key-env', help=_('Environment variable that holds the API key'))] = None,
    output: Annotated[Path | None, typer.Option('-o', '--output', help=_('Save the results to this .json or .csv file'))] = None,
    dry_run: Annotated[bool, typer.Option('--dry-run', help=_('Show pages, recipient and estimated cost without sending anything'))] = False,
    yes: Annotated[bool, typer.Option('-y', '--yes', help=_('Send the pages without asking for confirmation'))] = False,
    workers: Annotated[int, typer.Option('-n', '--workers', min=1, help=_('Maximum number of pages read at the same time'))] = DEFAULT_WORKERS,
    wait: Annotated[bool, typer.Option('--wait/--no-wait', help=_('When a subscription is almost used up, wait for its renewal or stop'))] = True,
    show_progress: Annotated[bool, typer.Option('--progress', help=_('With --format json, report each page on stderr as a line of JSON'))] = False,
    output_format: FormatOption = OutputFormat.TEXT,
    verbose: Annotated[
        int, typer.Option('-v', '--verbose', count=True, help=_('Increase logging verbosity; repeat for DEBUG logging and full tracebacks'))
    ] = 0,
) -> None:
    _configure_logging(verbose)
    json_mode = output_format is OutputFormat.JSON
    may_ask = _is_interactive_terminal() and not json_mode

    if output is not None and output.suffix.lower() not in SUFFIXES:
        raise typer.BadParameter(_('The file name must end in .json or .csv.'), param_hint='--output')
    if output is not None and not output.absolute().parent.is_dir():
        raise typer.BadParameter(_('The folder {folder} does not exist.', folder=output.absolute().parent), param_hint='--output')
    try:
        if quick and locate:
            raise InputError('bad_options', _('--quick and --locate cannot be used together: a quick search does not read the flagged pages again.'))
        wanted = clean_surnames(surnames)
        reader = parse_reader(reader_name)
    except ValueError as exc:
        if json_mode:
            _fail(exc, output_format, 2)
        raise typer.BadParameter(str(exc)) from None

    cancel = threading.Event()
    payload: dict[str, Any] | None = None
    try:
        selected = load_pages(folder)
        if not selected:
            raise InputError('no_images', _('There are no images in {folder}.', folder=folder))
        if pages is not None:
            selected = select_pages(selected, pages)

        if not json_mode:
            search_ui.render_plan(reader, wanted, len(selected), max_cost, quick=quick, locate=locate)
        if dry_run:
            if json_mode:
                known = library.already_read(folder, reader.name, wanted, quick=quick)
                plan = base_payload(folder, wanted, reader, selected, quick=quick, locate=locate)
                plan['operation'] = 'dry-run'
                plan['plan'] = {
                    'pages': page_ranges(p.number for p in selected),
                    'already_read': page_ranges(p.number for p in selected if p.path.name in known),
                    'subscription': reader.uses_account and not reader.billed_to,
                    'recipient': reader.recipient,
                    'usd_search': None if reader.recipe.usd_per_page is None else round(reader.recipe.usd_per_page * len(selected), 6),
                    'usd_per_flagged_page': reader.recipe.usd_per_flagged_page(quick=quick, locate=locate),
                }
                cli_json.emit(plan)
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
        engine = reader.engine(_api_key(reader, key_env, may_ask=may_ask), cache=user_data_dir() / 'search', wait=wait)

        progress = _json_progress(len(selected)) if json_mode and show_progress else search_ui.progress(len(selected), enabled=not json_mode)
        with _ctrl_c(cancel), progress as on_page:
            report = search(
                selected, wanted, engine, reader.recipe,
                quick=quick, locate=locate, max_cost=max_cost, workers=workers, cancel=cancel, on_page=on_page,
            )  # fmt: skip

        # The results on screen come first: a file that cannot be written must not hide them.
        payload = report_payload(folder, reader, report, locate=locate)
        with suppress(OSError):
            marks = library.marks(folder)
            for f in payload['result']['findings']:
                f['marks'] = marks.get(f['id'], {})
        if json_mode:
            cli_json.emit(payload)
        else:
            search_ui.render_report(payload['result'], len(report.pages), quick=quick)
        _remember(folder, reader, report, payload)
        if output is not None:
            save(output, payload)
            if not json_mode:
                search_ui.render_saved(output)
    except (KeyboardInterrupt, typer.Abort):
        cli_ui.render_error(_('Cancelled by user.'))
        raise typer.Exit(code=130) from None
    except (OSError, ValueError) as exc:
        if verbose >= 2:
            raise
        if payload is not None:  # the results were already shown
            cli_ui.render_error(str(exc))
            raise typer.Exit(code=1) from None
        _fail(exc, output_format)

    if may_ask and not yes:
        search_ui.render_support(report)
    if report.stopped == CANCELLED:
        raise typer.Exit(code=130)
    if not report.complete:
        raise typer.Exit(code=1)


@app.command('results', help=_('Show again what was found in a register, over all its searches'))
def results_command(
    folder: FolderArgument,
    surnames: Annotated[list[str] | None, typer.Argument(help=_('Only these surnames'))] = None,
    status: Annotated[list[Status] | None, typer.Option('--status', help=_('Only these results; repeat for more than one'))] = None,
    unmarked: Annotated[bool, typer.Option('--unmarked', help=_('Only the results that nobody has marked yet'))] = False,
    output: Annotated[Path | None, typer.Option('-o', '--output', help=_('Save the results to this .json or .csv file'))] = None,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        if output is not None and output.suffix.lower() not in SUFFIXES:
            raise InputError('bad_output', _('The file name must end in .json or .csv.'))
        result = library.results(folder, surnames or None)
        kept = {s.value for s in status or Status}
        result['findings'] = [f for f in result['findings'] if f['status'] in kept and not (unmarked and f['marks'])]
        payload = {
            'schema_version': cli_json.SCHEMA_VERSION,
            'operation': 'results',
            'source': {'directory': str(folder.resolve())},
            'result': result,
        }
        if output_format is OutputFormat.JSON:
            cli_json.emit(payload)
        else:
            search_ui.render_results(result)
        if output is not None:
            save(output, payload)
            if output_format is OutputFormat.TEXT:
                search_ui.render_saved(output)
    except (OSError, ValueError) as exc:
        _fail(exc, output_format)


@app.command('mark', help=_('Write down whether results are the person you look for'))
def mark_command(
    folder: FolderArgument,
    mark: Annotated[Mark, typer.Argument(help=_('yes: right person; no: wrong; later: to see again; clear: remove the mark'))],
    ids: Annotated[list[str], typer.Argument(help=_('Results, by the ID shown by search and results'))],
    author: Annotated[Author | None, typer.Option('--by', help=_('Who decides: each has its own mark. Default: user in a terminal, agent otherwise'))] = None,
    note: Annotated[str | None, typer.Option('--note', help=_('Why, in a few words'))] = None,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    author = author or (Author.USER if _is_interactive_terminal() else Author.AGENT)
    try:
        changed = library.mark(folder, ids, None if mark is Mark.CLEAR else mark.value, author.value, note)
    except (OSError, ValueError) as exc:
        _fail(exc, output_format)
    if output_format is OutputFormat.JSON:
        _emit('mark', {'marked': [{'id': f['id'], 'marks': f['marks'], 'previous': f['previous']} for f in changed]})
    else:
        search_ui.render_findings(changed)


@app.command('list', help=_('List the registers downloaded or searched on this computer'))
def list_command(output_format: FormatOption = OutputFormat.TEXT) -> None:
    registers = library.registers()
    if output_format is OutputFormat.JSON:
        _emit('list', {'registers': registers})
    else:
        search_ui.render_registers(registers)


def _render_or_emit(operation: str, register: str, output_format: OutputFormat, message: str) -> None:
    if output_format is OutputFormat.JSON:
        _emit(operation, {'register': next((r for r in library.registers() if r['id'] == register), {'id': register})})
    else:
        cli_ui.console.print(message, markup=False)


@app.command('add', help=_('Add a folder of images to the list of registers'))
def add_command(folder: FolderArgument, output_format: FormatOption = OutputFormat.TEXT) -> None:
    try:
        if not load_pages(folder):
            raise InputError('no_images', _('There are no images in {folder}.', folder=folder))
        library.remember(folder)
    except (OSError, ValueError) as exc:
        _fail(exc, output_format)
    _render_or_emit('add', library.register_id(folder), output_format, _('Added to the list: {folder}', folder=folder.resolve()))


@app.command('relocate', help=_('Tell where the folder of a register is now: results and marks follow it'))
def relocate_command(
    register: Annotated[str, typer.Argument(help=_('The old folder, or the ID shown by list --format json'))],
    folder: FolderArgument,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        now = library.relocate(library.find(register), folder)
    except (OSError, ValueError) as exc:
        _fail(exc, output_format)
    _render_or_emit('relocate', now, output_format, _('The register is now in {folder}', folder=folder.resolve()))


@app.command('forget', help=_('Take a register off the list, without touching its images'))
def forget_command(
    register: Annotated[str, typer.Argument(help=_('The folder, or the ID shown by list --format json'))],
    delete_results: Annotated[bool, typer.Option('--delete-results', help=_('Also delete its results and marks for good'))] = False,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        found = library.find(register)
        library.forget(found, delete_results=delete_results)
    except (OSError, ValueError) as exc:
        _fail(exc, output_format)
    kept = _('Off the list. Results and marks are kept: they come back if you add the folder again.')
    _render_or_emit('forget', found, output_format, _('Off the list. Results and marks were deleted.') if delete_results else kept)


@app.command('check', help=_('Check whether the services that read the pages are ready, without sending anything'))
def check_command(
    services: Annotated[list[str] | None, typer.Argument(help=f'{", ".join(SERVICE_NAMES)}; {_("default: all")}')] = None,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    names = [s.strip().lower() for s in services or SERVICE_NAMES]
    json_mode = output_format is OutputFormat.JSON
    try:
        with cli_ui.loading(_('Checking…'), enabled=not json_mode), ThreadPoolExecutor(len(names)) as pool:
            states = list(pool.map(check, names))
    except ValueError as exc:
        _fail(exc, output_format, 2)
    if json_mode:
        _emit('check', {'services': states})
    else:
        for state in states:
            search_ui.render_check(state)
    if not (all if services else any)(state['ready'] for state in states):
        raise typer.Exit(code=1)


@app.command('models', help=_('List the models a service offers for "antenati search"'))
def models_command(
    service: Annotated[str, typer.Argument(help=', '.join(SERVICE_NAMES))],
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    service = service.strip().lower()
    json_mode = output_format is OutputFormat.JSON
    try:
        with cli_ui.loading(_('Asking for the list of models…'), enabled=not json_mode):
            models = list_models(service)
    except ValueError as exc:
        _fail(exc, output_format)
    if json_mode:
        _emit('models', {'service': service, 'models': [{'with': f'{service}:{m.name}', 'name': m.description, 'default': m.default} for m in models]})
    else:
        search_ui.render_models(service, models)


def main() -> None:
    cli_json.run_app(app, sys.argv[1:])
