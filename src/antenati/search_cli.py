# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The ``antenati search`` and ``antenati models`` commands."""

from __future__ import annotations

import os
import signal
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import typer

from antenati import cli_json, cli_ui, search_ui
from antenati.cli import OutputFormat, _configure_logging, _is_interactive_terminal
from antenati.filesystem import user_data_dir
from antenati.i18n import _
from antenati.search import CANCELLED, DEFAULT_SERVICE, Reader, clean_surnames, load_pages, parse_reader, search, select_pages
from antenati.search.catalogue import list_models
from antenati.search.export import SUFFIXES, base_payload, report_payload, save

DEFAULT_MAX_COST = 0.50  # USD
DEFAULT_WORKERS = 4

app = typer.Typer(add_completion=False, rich_markup_mode='rich', context_settings={'help_option_names': ['-h', '--help']})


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
            raise ValueError(_('The environment variable {name} is missing or empty.', name=variable))
        return key
    if not reader.key_variable:
        return None
    if key := os.environ.get(reader.key_variable, '').strip():
        return key
    if not may_ask:
        raise ValueError(_('The API key is missing: put it in the environment variable {name}.', name=reader.key_variable))
    return typer.prompt(_('API key for {service} (neither shown nor saved)', service=reader.service), hide_input=True, err=True).strip()


@app.command('search', help=_('Search surnames in the pages of a downloaded register, using AI models that read handwriting'))
def search_command(
    folder: Annotated[Path, typer.Argument(exists=True, file_okay=False, help=_('Folder with the page images'))],
    surnames: Annotated[list[str], typer.Argument(help=_('Surnames to search for; quote those with a space, such as "De Luca"'))],
    reader_name: Annotated[
        str,
        typer.Option('--with', metavar='SERVICE[:MODEL]', help=_('Who reads the pages: openrouter, claude, codex or ollama, and optionally the model')),
    ] = DEFAULT_SERVICE,
    pages: Annotated[str | None, typer.Option('--pages', help=_('Only these pages, counted from 1, such as 18,40-45'))] = None,
    max_cost: Annotated[float, typer.Option('--max-cost', min=0, help=_('Stop when this many USD have been spent'))] = DEFAULT_MAX_COST,
    key_env: Annotated[str | None, typer.Option('--key-env', help=_('Environment variable that holds the API key'))] = None,
    output: Annotated[Path | None, typer.Option('-o', '--output', help=_('Save the results to this .json or .csv file'))] = None,
    dry_run: Annotated[bool, typer.Option('--dry-run', help=_('Show pages, recipient and estimated cost without sending anything'))] = False,
    yes: Annotated[bool, typer.Option('-y', '--yes', help=_('Send the pages without asking for confirmation'))] = False,
    workers: Annotated[int, typer.Option('-n', '--workers', min=1, help=_('Maximum number of pages read at the same time'))] = DEFAULT_WORKERS,
    output_format: Annotated[OutputFormat, typer.Option('--format', help=_('Output format: text or machine-readable JSON'))] = OutputFormat.TEXT,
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
        wanted = clean_surnames(surnames)
        reader = parse_reader(reader_name)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from None

    cancel = threading.Event()
    try:
        selected = load_pages(folder)
        if not selected:
            raise ValueError(_('There are no images in {folder}.', folder=folder))
        if pages is not None:
            selected = select_pages(selected, pages)

        if not json_mode:
            search_ui.render_plan(reader, wanted, len(selected), max_cost)
        if dry_run:
            if json_mode:
                payload = base_payload(folder, wanted, reader, selected)
                payload['operation'] = 'dry-run'
                payload['plan'] = {
                    'recipient': reader.recipient,
                    'usd_search': None if reader.recipe.usd_per_page is None else round(reader.recipe.usd_per_page * len(selected), 6),
                    'usd_per_flagged_page': reader.recipe.usd_per_reading,
                    'items': [{'page': p.number, 'file': p.path.name, 'label': p.label} for p in selected],
                }
                cli_json.emit(payload)
            return

        if not yes:
            if not may_ask:
                raise ValueError(_('Add --yes to send the pages without being asked for confirmation.'))
            if not typer.confirm(_('Continue?'), default=False):
                raise typer.Exit(code=1)
        engine = reader.engine(_api_key(reader, key_env, may_ask=may_ask), cache=user_data_dir() / 'search')

        with _ctrl_c(cancel), search_ui.progress(len(selected), enabled=not json_mode) as on_page:
            report = search(selected, wanted, engine, reader.recipe, max_cost=max_cost, workers=workers, cancel=cancel, on_page=on_page)

        # The results on screen come first: a file that cannot be written must not hide them.
        payload = report_payload(folder, reader, report)
        if json_mode:
            cli_json.emit(payload)
        else:
            search_ui.render_report(report)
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
        cli_ui.render_error(str(exc))
        raise typer.Exit(code=1) from None

    if may_ask and not yes:
        search_ui.render_support(report)
    if report.stopped == CANCELLED:
        raise typer.Exit(code=130)
    if not report.complete:
        raise typer.Exit(code=1)


@app.command('models', help=_('List the models a service offers for "antenati search"'))
def models_command(
    service: Annotated[str, typer.Argument(help='openrouter, claude, codex, ollama')],
) -> None:
    try:
        with cli_ui.loading(_('Asking for the list of models…')):
            models = list_models(service.strip().lower())
    except ValueError as exc:
        cli_ui.render_error(str(exc))
        raise typer.Exit(code=1) from None
    search_ui.render_models(service.strip().lower(), models)


def main() -> None:
    app(prog_name='antenati', args=sys.argv[1:])
