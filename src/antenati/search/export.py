# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Search results as JSON and CSV files."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from .pages import Page
from .pipeline import CONFIRMED, SIMILAR, TO_CHECK, PageResult, Report
from .recipes import Reader

SCHEMA_VERSION = 1
SUFFIXES = ('.json', '.csv')
NOT_READ = 'not_read'
_COLUMNS = ('status', 'surname', 'written_as', 'page', 'file', 'label', 'person', 'role', 'event', 'date', 'number', 'others', 'note')


def base_payload(folder: Path, surnames: list[str], reader: Reader, pages: list[Page]) -> dict[str, Any]:
    return {
        'schema_version': SCHEMA_VERSION,
        'source': {'directory': str(folder), 'pages': len(pages)},
        'options': {'surnames': surnames, 'service': reader.service, 'models': reader.recipe.models, 'measured': reader.recipe.measured},
    }


def _page(result: PageResult) -> dict[str, Any]:
    return {'page': result.page.number, 'file': result.page.path.name, 'label': result.page.label, 'canvas_id': result.page.canvas_id}


def report_payload(folder: Path, reader: Reader, report: Report) -> dict[str, Any]:
    """`report` holds only the pages asked for."""
    payload = base_payload(folder, report.surnames, reader, [p.page for p in report.pages])
    payload['operation'] = 'search'
    payload['result'] = {
        'complete': report.complete,
        'stopped': report.stopped,
        'cost_usd': round(report.cost, 6),
        'cost_known': report.cost_known,
        'requests': report.questions,
        'findings': [
            {
                **_page(p),
                'status': f.status,
                'surname': f.surname,
                'written_as': f.written_as,
                'reread': f.read,
                'maybe_blank': p.blank,
                'records': f.records,
                'near': f.near,
            }
            for status in (CONFIRMED, SIMILAR, TO_CHECK)
            for p, f in report.findings(status)
        ],
        'never_seen': report.not_found(),
        'unread': [{**_page(p), 'error': p.error} for p in report.unread],
    }
    return payload


def _cell(value: object) -> object:
    """Transcribed text must not be taken for a formula by a spreadsheet."""
    return f"'{value}" if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t')) else value


def _csv(payload: dict[str, Any]) -> str:
    rows: list[dict[str, Any]] = []
    for f in payload['result']['findings']:
        for record in f['records'] or [{}]:
            near = '; '.join(r['person'] for r in f['near'])
            rows.append({**f, **record, 'others': '; '.join(record.get('others') or []), 'note': near})
    # Without them, a surname missing from the file would look absent from the register.
    rows += [{**p, 'status': NOT_READ, 'note': p['error']} for p in payload['result']['unread']]
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(_COLUMNS)
    writer.writerows([_cell(row.get(c)) for c in _COLUMNS] for row in rows)
    return out.getvalue()


def save(path: Path, payload: dict[str, Any]) -> None:
    """Write `payload` in the format given by the extension, replacing the file."""
    if path.suffix.lower() == '.csv':
        path.write_text(_csv(payload), encoding='utf-8-sig', newline='')  # spreadsheets need the mark to read accents
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
