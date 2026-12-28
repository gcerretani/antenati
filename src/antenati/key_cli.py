# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""``antenati key``: the API key kept in the credential store of the operating system."""

from __future__ import annotations

import sys
from typing import Annotated

import typer

from antenati import cli_ui
from antenati.cli import OutputFormat, _is_interactive_terminal
from antenati.cli_common import FormatOption, emit, fail
from antenati.i18n import _
from antenati.search import keys

app = typer.Typer(no_args_is_help=True, help=_('Save an API key in the credential store of this computer, or delete it: save, delete'))
ServiceArgument = Annotated[str, typer.Argument(help=_('The service the key is for'))]


@app.command('save', help=_('Ask for an API key and save it, so that it is not needed any more at each search'))
def save_command(service: ServiceArgument = 'openrouter', output_format: FormatOption = OutputFormat.TEXT) -> None:
    try:
        # Never an argument: it would stay in the history of the terminal.
        key = (
            typer.prompt(_('API key for {service} (not shown)', service=service), hide_input=True, err=True)
            if _is_interactive_terminal()
            else sys.stdin.readline()
        )
        keys.save(service, key)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    if output_format is OutputFormat.JSON:
        emit('key save', {'service': service, 'saved': True})
    else:
        cli_ui.console.print(_('Key saved in the credential store of this computer.'), markup=False)


@app.command('delete', help=_('Delete a saved API key'))
def delete_command(service: ServiceArgument = 'openrouter', output_format: FormatOption = OutputFormat.TEXT) -> None:
    try:
        deleted = keys.delete(service)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    if output_format is OutputFormat.JSON:
        emit('key delete', {'service': service, 'deleted': deleted})
    else:
        cli_ui.console.print(_('Key deleted.') if deleted else _('There was no saved key.'), markup=False)
