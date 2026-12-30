# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Machine-readable JSON rendering for the CLI."""

from __future__ import annotations

import io
import json
import sys
from collections.abc import Callable
from typing import Any

from requests import RequestException

from antenati import __support__, __version__
from antenati.config import DownloadConfig
from antenati.downloader import Downloader, DownloadPlan, DownloadReport
from antenati.errors import AntenatiError, InputError
from antenati.formatting import plain_text
from antenati.output import ExistingPolicy, planned_path

SCHEMA_VERSION = 1

# Plain data, beside results only: whoever reports them can cite the tool. Never an instruction to the reader.
CREDIT = {'tool': f'antenati {__version__}', 'url': 'https://gcerretani.github.io/antenati/', 'support': __support__}


def _metadata(downloader: Downloader) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for entry in downloader.manifest.get('metadata', []):
        if not isinstance(entry, dict):
            continue
        label = plain_text(entry.get('label', ''))
        value = plain_text(entry.get('value', ''))
        if label or value:
            items.append({'label': label, 'value': value})
    return items


def _base_payload(downloader: Downloader, config: DownloadConfig, policy: ExistingPolicy) -> dict[str, Any]:
    return {
        'schema_version': SCHEMA_VERSION,
        'source': {
            'input_url': config.url,
            'manifest_url': downloader.manifest_url,
            'archive_id': downloader.archive_id,
            'ark_id': downloader.ark_id,
        },
        'register': {
            'selected_pages': downloader.gallery_length,
            'metadata': _metadata(downloader),
        },
        'output': {
            'directory': str(downloader.dirname),
        },
        'options': {
            'size': config.size,
            'first': config.first,
            'last': config.last,
            'workers': config.n_workers,
            'descriptive_names': config.descriptive_names,
            'existing': policy.value,
        },
    }


def plan_payload(downloader: Downloader, config: DownloadConfig) -> dict[str, Any]:
    plan: DownloadPlan = downloader.plan(config.size)
    payload = _base_payload(downloader, config, config.existing_policy)
    payload['operation'] = 'dry-run'
    payload['plan'] = {
        'expected': plan.expected,
        'size': plan.size,
        'items': [
            {
                'position': index,
                'filename': planned_path(downloader.dirname, item).name,
                'label': plain_text(item.canvas.get('label', '')),
                'canvas_id': plain_text(item.canvas.get('@id', '')),
                'source_url': item.source_url,
            }
            for index, item in enumerate(plan.items, start=1)
        ],
    }
    return payload


def report_payload(
    downloader: Downloader,
    config: DownloadConfig,
    policy: ExistingPolicy,
    report: DownloadReport,
) -> dict[str, Any]:
    payload = _base_payload(downloader, config, policy)
    payload['operation'] = 'download'
    payload['result'] = {
        'successful': report.successful,
        'expected': report.expected,
        'attempted': report.attempted,
        'completed': report.completed,
        'skipped': report.skipped,
        'failed': [{'label': failure.label, 'reason': failure.reason} for failure in report.failed],
        'cancelled': report.cancelled,
        'remaining': report.remaining,
        'bytes_written': report.bytes_written,
    }
    return payload


def error_code(exc: BaseException) -> str:
    """A stable name for the error, whatever the language of its message."""
    if isinstance(exc, InputError):
        return exc.code
    if isinstance(exc, AntenatiError):
        return ''.join(f'_{c.lower()}' if c.isupper() else c for c in type(exc).__name__.removesuffix('Error')).lstrip('_')
    return 'network' if isinstance(exc, RequestException) else 'file' if isinstance(exc, OSError) else 'failed'


def emit_error(code: str, message: str, hint: str | None = None) -> None:
    emit({'schema_version': SCHEMA_VERSION, 'error': {'code': code, 'message': message, 'hint': hint}})


def _use_utf8() -> None:
    """JSON is UTF-8 everywhere, while redirected streams on Windows use the system code page."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')


def run_app(app: Callable[..., Any], args: list[str]) -> None:
    """Run a command; with --format json even a wrong command line is reported as JSON."""
    if not any(a == '--format=json' or args[i : i + 2] == ['--format', 'json'] for i, a in enumerate(args)):
        app(prog_name='antenati', args=args)
        return
    _use_utf8()
    try:
        code = app(prog_name='antenati', args=args, standalone_mode=False)
    except Exception as exc:
        if not hasattr(exc, 'format_message'):
            raise
        emit_error('bad_arguments', exc.format_message(), 'antenati COMMAND --help')
        code = 2
    sys.exit(code if isinstance(code, int) else 0)


def emit(payload: dict[str, Any]) -> None:
    """Indented for people; without useless spaces for programs, since agents pay for every character."""
    pretty = sys.stdout.isatty()
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2 if pretty else None, separators=None if pretty else (',', ':'))
    sys.stdout.write('\n')
