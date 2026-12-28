# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""``antenati register``: the list of the registers on this computer."""

from __future__ import annotations

from typing import Annotated

import typer

from antenati import cli, cli_json, cli_ui, library, search_ui
from antenati.cli import OutputFormat
from antenati.cli_common import ArchiveOption, FolderArgument, FormatOption, NeverOption, PlaceOption, emit, fail
from antenati.errors import InputError
from antenati.i18n import _
from antenati.search import load_pages

app = typer.Typer(no_args_is_help=True, help=_('Manage the list of the registers on this computer: list, add, complete, relocate, forget'))


@app.command('list', help=_('List the registers downloaded or searched on this computer'))
def list_command(
    archive: ArchiveOption = None,
    place: PlaceOption = None,
    to_judge: Annotated[bool, typer.Option('--to-judge', help=_('Only those with results still to judge'))] = False,
    never_searched: NeverOption = False,
    partly_read: Annotated[bool, typer.Option('--partly-read', help=_('Only those read in part'))] = False,
    unfinished: Annotated[bool, typer.Option('--unfinished', help=_('Only those with a search that was interrupted'))] = False,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    only = [
        name
        for name, wanted in (('to_judge', to_judge), ('never_searched', never_searched), ('partly_read', partly_read), ('unfinished', unfinished))
        if wanted
    ]
    # Without conditions the damaged ones are shown too.
    registers = library.matching(archive, place, only) if archive or place or only else library.registers()
    if output_format is OutputFormat.JSON:
        emit('register list', {'registers': registers})
    else:
        search_ui.render_registers(registers)


def _tell(operation: str, register: str, output_format: OutputFormat, message: str) -> None:
    if output_format is OutputFormat.JSON:
        emit(f'register {operation}', {'register': next((r for r in library.registers() if r['id'] == register), {'id': register})})
    else:
        cli_ui.console.print(message, markup=False)


@app.command('add', help=_('Add a folder of images to the list of registers'))
def add_command(folder: FolderArgument, output_format: FormatOption = OutputFormat.TEXT) -> None:
    try:
        if not load_pages(folder):
            raise InputError('no_images', _('There are no images in {folder}.', folder=folder))
        library.remember(folder)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    _tell('add', library.register_id(folder), output_format, _('Added to the list: {folder}', folder=folder.resolve()))


@app.command('complete', help=_('Download the pages of a register that are not on this computer'))
def complete_command(
    register: Annotated[str, typer.Argument(help=_('The folder, or the ID shown by "register list --format json"'))],
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        origin = library.origin(library.find(register))
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    names = ['--descriptive-names'] if origin['descriptive_names'] else []
    options = ['--size', str(origin['size'] or 0), '--output', origin['folder'], '--existing', 'resume', '--format', output_format.value]
    cli_json.run_app(cli.app, [origin['url'], *options, *names])


@app.command('relocate', help=_('Tell where the folder of a register is now: results and marks follow it'))
def relocate_command(
    register: Annotated[str, typer.Argument(help=_('The old folder, or the ID shown by "register list --format json"'))],
    folder: FolderArgument,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        now = library.relocate(library.find(register), folder)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    _tell('relocate', now, output_format, _('The register is now in {folder}', folder=folder.resolve()))


@app.command('forget', help=_('Take a register off the list, without touching its images'))
def forget_command(
    register: Annotated[str, typer.Argument(help=_('The folder, or the ID shown by "register list --format json"'))],
    delete_results: Annotated[bool, typer.Option('--delete-results', help=_('Also delete its results and marks for good'))] = False,
    output_format: FormatOption = OutputFormat.TEXT,
) -> None:
    try:
        found = library.find(register)
        library.forget(found, delete_results=delete_results)
    except (OSError, ValueError) as exc:
        fail(exc, output_format)
    kept = _('Off the list. Results and marks are kept: they come back if you add the folder again.')
    _tell('forget', found, output_format, _('Off the list. Results and marks were deleted.') if delete_results else kept)
