# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""What every subcommand of the command line shares."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, NoReturn

import typer

from antenati import cli_json, cli_ui
from antenati.cli import OutputFormat
from antenati.i18n import _

FormatOption = Annotated[OutputFormat, typer.Option('--format', help=_('Output format: text or machine-readable JSON'))]
ArchiveOption = Annotated[str | None, typer.Option('--archive', help=_('Only the registers of this archive: a part of its name is enough'))]
PlaceOption = Annotated[str | None, typer.Option('--place', help=_('Only the registers of this place: a part of its name is enough'))]
NeverOption = Annotated[bool, typer.Option('--never-searched', help=_('Only those where no surname was searched for yet'))]
FolderArgument = Annotated[Path, typer.Argument(exists=True, file_okay=False, help=_('Folder with the page images'))]


def fail(exc: Exception, output_format: OutputFormat, code: int = 1) -> NoReturn:
    if output_format is OutputFormat.JSON:
        cli_json.emit_error(cli_json.error_code(exc), str(exc), getattr(exc, 'hint', None))
    else:
        cli_ui.render_error(str(exc))
    raise typer.Exit(code=code) from None


def emit(operation: str, result: dict[str, Any], **more: Any) -> None:
    cli_json.emit({'schema_version': cli_json.SCHEMA_VERSION, 'operation': operation, **more, 'result': result})
