# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the commands that search share: the API key, how it goes, Ctrl+C, and remembering what was found."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

import typer

from antenati import cli_ui, library
from antenati.errors import InputError
from antenati.i18n import _
from antenati.search import PageResult, Reader, Report, keys
from antenati.search.export import finding_payload

DEFAULT_MAX_COST = 0.50  # USD
DEFAULT_WORKERS = 4

# The options of the commands that search
ReaderOption = Annotated[
    str,
    typer.Option('--with', metavar='SERVICE[:MODEL]', help=_('Who reads the pages: openrouter, claude, codex or ollama, and optionally the model')),
]
QuickOption = Annotated[bool, typer.Option('--quick', help=_('Only flag the pages to look at, without reading them again: cheaper, nothing is confirmed'))]
LocateOption = Annotated[bool, typer.Option('--locate', help=_('Also find where the surnames are written on the page, for --format json and the app'))]
MaxCostOption = Annotated[
    float, typer.Option('--max-cost', min=0, help=_('Stop when this many USD have been spent; subscriptions and local models have no price'))
]
KeyEnvOption = Annotated[str | None, typer.Option('--key-env', help=_('Environment variable that holds the API key'))]
DryRunOption = Annotated[bool, typer.Option('--dry-run', help=_('Show pages, recipient and estimated cost without sending anything'))]
YesOption = Annotated[bool, typer.Option('-y', '--yes', help=_('Send the pages without asking for confirmation'))]
WorkersOption = Annotated[int, typer.Option('-n', '--workers', min=1, help=_('Maximum number of pages read at the same time'))]
WaitOption = Annotated[bool, typer.Option('--wait/--no-wait', help=_('When a subscription is almost used up, wait for its renewal or stop'))]
ProgressOption = Annotated[bool, typer.Option('--progress', help=_('With --format json, report each page on stderr as a line of JSON'))]

VerboseOption = Annotated[int, typer.Option('-v', '--verbose', count=True, help=_('Increase logging verbosity; repeat for DEBUG logging and full tracebacks'))]


class _JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({'event': 'log', 'level': record.levelname.lower(), 'message': record.getMessage()}, ensure_ascii=False)


@contextmanager
def json_progress(total: int, **about: Any) -> Iterator[Callable[[PageResult, Report], None]]:
    """One JSON object for each line of stderr, warnings included, so a program can follow a long search."""

    def tell(**event: Any) -> None:
        print(json.dumps(event, ensure_ascii=False), file=sys.stderr, flush=True)

    def on_page(page: PageResult, report: Report) -> None:
        found = [{k: f[k] for k in ('id', 'status')} for f in (finding_payload(page, x) for x in page.findings)]
        tell(event='page', page=page.page.number, done=len(report.pages), total=total, cost_usd=round(report.cost, 6), findings=found, error=page.error)

    handlers = [(h, h.formatter) for h in logging.getLogger().handlers]
    for handler, _old in handlers:
        handler.setFormatter(_JsonLines())
    tell(event='start', total=total, **about)
    try:
        yield on_page
    finally:
        for handler, old in handlers:
            handler.setFormatter(old)


@contextmanager
def ctrl_c(cancel: threading.Event, *, as_json: bool = False) -> Iterator[None]:
    """The first Ctrl+C lets the requests already sent, and paid for, come back; the second quits at once. `as_json` keeps stderr one object for each line."""

    def stop(_signal: int, _frame: object) -> None:
        if cancel.is_set():
            cli_ui.console.show_cursor(True)
            os._exit(130)
        cancel.set()
        text = _('Stopping: waiting for the pages already sent. Press Ctrl+C again to quit now.')
        if as_json:
            print(json.dumps({'event': 'stopping', 'message': text}, ensure_ascii=False), file=sys.stderr, flush=True)
        else:
            cli_ui.error_console.print(text, markup=False)

    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.signal(signal.SIGINT, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def api_key(reader: Reader, variable: str | None, *, may_ask: bool) -> str | None:
    if variable:
        if not (key := os.environ.get(variable, '').strip()):
            raise InputError('missing_key', _('The environment variable {name} is missing or empty.', name=variable))
        return key
    if not reader.key_variable:
        return None
    if found := keys.find(reader.service):
        return found[0]
    if not may_ask:
        raise InputError(
            'missing_key',
            _('The API key is missing: save it with "antenati key save", or put it in the environment variable {name}.', name=reader.key_variable),
            'antenati check shows the services that are ready',
        )
    return typer.prompt(_('API key for {service} (neither shown nor saved)', service=reader.service), hide_input=True, err=True).strip()


def remember(folder: Path, reader: Reader, report: Report, payload: dict[str, Any]) -> None:
    read = [p.page.path.name for p in report.pages if p.complete]
    if not read and not payload['result']['findings']:
        return
    try:
        library.save_search(folder, reader.name, report.surnames, payload['result']['findings'], read)
    except OSError as exc:
        logging.getLogger(__name__).warning('Cannot keep the results for "antenati results": %s', exc)
