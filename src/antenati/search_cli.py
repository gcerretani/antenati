# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The commands that search registers and handle what was found: search, results, mark, check, models."""

from __future__ import annotations

import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

import typer

from antenati import cli_json, cli_ui, key_cli, library, register_cli, register_search_cli, search_ui
from antenati.cli import OutputFormat, _configure_logging, _is_interactive_terminal
from antenati.cli_common import FolderArgument, FormatOption, emit, fail
from antenati.errors import InputError
from antenati.filesystem import user_data_dir
from antenati.i18n import _
from antenati.search import (
    CANCELLED,
    DEFAULT_SERVICE,
    SERVICE_NAMES,
    clean_surnames,
    load_pages,
    parse_reader,
    search,
    select_pages,
)
from antenati.search.catalogue import list_models
from antenati.search.export import SUFFIXES, base_payload, report_payload, save
from antenati.search.pages import page_ranges
from antenati.search.readiness import check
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

app = typer.Typer(add_completion=False, rich_markup_mode='rich', context_settings={'help_option_names': ['-h', '--help']})
register_search_cli.register(register_cli.app)
app.add_typer(register_cli.app, name='register')
app.add_typer(key_cli.app, name='key')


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


@app.command('search', help=_('Search surnames in the pages of a downloaded register, using AI models that read handwriting'))
def search_command(
    folder: FolderArgument,
    surnames: Annotated[list[str], typer.Argument(help=_('Surnames to search for; quote those with a space, such as "De Luca"'))],
    reader_name: ReaderOption = DEFAULT_SERVICE,
    pages: Annotated[str | None, typer.Option('--pages', help=_('Only these pages, counted from 1, such as 18,40-45'))] = None,
    quick: QuickOption = False,
    locate: LocateOption = False,
    max_cost: MaxCostOption = DEFAULT_MAX_COST,
    key_env: KeyEnvOption = None,
    output: Annotated[Path | None, typer.Option('-o', '--output', help=_('Save the results to this .json or .csv file'))] = None,
    dry_run: DryRunOption = False,
    yes: YesOption = False,
    workers: WorkersOption = DEFAULT_WORKERS,
    wait: WaitOption = True,
    show_progress: ProgressOption = False,
    output_format: FormatOption = OutputFormat.TEXT,
    verbose: VerboseOption = 0,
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
            fail(exc, output_format, 2)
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
        engine = reader.engine(api_key(reader, key_env, may_ask=may_ask), cache=user_data_dir() / 'search', wait=wait)

        with suppress(OSError):  # an interrupted search can be continued
            library.begin_search(folder, reader.name, wanted, [p.path.name for p in selected], quick=quick)

        progress = json_progress(len(selected)) if json_mode and show_progress else search_ui.progress(len(selected), enabled=not json_mode)
        with ctrl_c(cancel, as_json=json_mode and show_progress), progress as on_page:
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
        remember(folder, reader, report, payload)
        if output is not None:
            save(output, payload)
            if not json_mode:
                search_ui.render_saved(output)
    except (KeyboardInterrupt, typer.Abort):
        fail(InputError(CANCELLED, _('Cancelled by user.')), output_format, 130)
    except (OSError, ValueError) as exc:
        if verbose >= 2:
            raise
        if payload is not None:  # the results were already shown
            cli_ui.render_error(str(exc))
            raise typer.Exit(code=1) from None
        fail(exc, output_format)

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
        fail(exc, output_format)


@app.command('surnames', help=_('Show in which registers a surname was found, not seen or never searched for; without a surname, list them all'))
def surnames_command(
    surname: Annotated[str | None, typer.Argument(help=_('Only this surname'))] = None,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    result = library.surname(surname) if surname else {'surnames': library.surnames()}
    if output_format is OutputFormat.JSON:
        emit('surnames', result)
    elif surname:
        search_ui.render_surname(result)
    else:
        search_ui.render_surnames(result['surnames'])


@app.command('mark', help=_('Write down whether results are the person you look for'))
def mark_command(
    folder: FolderArgument,
    mark: Annotated[Mark, typer.Argument(help=_('yes: right person; no: wrong; later: to see again; clear: remove the mark'))],
    ids: Annotated[list[str], typer.Argument(help=_('Results, by the ID shown by search and results'))],
    author: Annotated[Author | None, typer.Option('--by', help=_('Who decides: each has its own mark. Default: user in a terminal, agent otherwise'))] = None,
    note: Annotated[str | None, typer.Option('--note', help=_('Why, in a few words'))] = None,
    people: Annotated[list[str] | None, typer.Option('--person', help=_('Who it is about, if a result has more than one person; can be repeated'))] = None,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    author = author or (Author.USER if _is_interactive_terminal() else Author.AGENT)
    try:
        changed = library.mark(folder, ids, None if mark is Mark.CLEAR else mark.value, author.value, note, people)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    if output_format is OutputFormat.JSON:
        emit('mark', {'marked': [{'id': f['id'], 'marks': f['marks'], 'previous': f['previous']} for f in changed]})
    else:
        search_ui.render_findings(changed)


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
        fail(exc, output_format, 2)
    if json_mode:
        emit('check', {'services': states})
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
        fail(exc, output_format)
    if json_mode:
        emit('models', {'service': service, 'models': [{'with': f'{service}:{m.name}', 'name': m.description, 'default': m.default} for m in models]})
    else:
        search_ui.render_models(service, models)


def main() -> None:
    cli_json.run_app(app, sys.argv[1:])
