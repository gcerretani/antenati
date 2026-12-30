# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Search results as JSON and CSV files."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from antenati.cli_json import CREDIT
from antenati.library import finding_id

from .pages import Page
from .pipeline import CANCELLED, CONFIRMED, QUOTA, SIMILAR, SPENDING_LIMIT, TO_CHECK, Finding, PageResult, Report
from .reading import by_act
from .recipes import Reader

SCHEMA_VERSION = 1
SUFFIXES = ('.json', '.csv')
NOT_READ = 'not_read'
_COLUMNS = ('status', 'surname', 'written_as', 'page', 'file', 'label', 'person', 'role', 'event', 'date', 'number', 'others', 'note', 'id', 'marks')


def base_payload(folder: Path, surnames: list[str], reader: Reader, pages: list[Page], *, quick: bool = False, locate: bool = False) -> dict[str, Any]:
    return {
        'schema_version': SCHEMA_VERSION,
        'source': {'directory': str(folder.resolve()), 'pages': len(pages)},
        'options': {
            'surnames': surnames,
            'service': reader.service,
            'models': reader.recipe.models_for(quick=quick, locate=locate),
            'measured': reader.recipe.measured,
            'quick': quick,
            'locate': locate,
        },
    }


def _page(page: Page) -> dict[str, Any]:
    return {'page': page.number, 'path': str(page.path.resolve()), 'label': page.label, 'url': page.canvas_id}


def finding_payload(result: PageResult, finding: Finding) -> dict[str, Any]:
    """The only form in which a result is shown, saved and exported."""
    return {
        'id': finding_id(result.page.path.name, finding.surname),
        'status': finding.status,
        'surname': finding.surname,
        **_page(result.page),
        'written_as': finding.written_as,
        'reread': finding.read,
        'maybe_blank': result.blank,
        'acts': by_act(finding.records),
        'near': by_act(finding.near),
        'places': finding.places,
    }


def _stopped(report: Report) -> dict[str, Any] | None:
    if not report.stopped:
        return None
    code = {CANCELLED: 'cancelled', SPENDING_LIMIT: 'spending_limit', QUOTA: 'quota'}.get(report.stopped, 'error')
    resume = report.resume_at and datetime.fromtimestamp(report.resume_at).astimezone().isoformat(timespec='seconds')
    return {'code': code, 'message': report.stopped, 'resume_at': resume}


def report_payload(folder: Path, reader: Reader, report: Report, *, locate: bool = False) -> dict[str, Any]:
    """`report` holds only the pages asked for."""
    payload = base_payload(folder, report.surnames, reader, [p.page for p in report.pages], quick=report.quick, locate=locate)
    payload['operation'] = 'search'
    payload['result'] = {
        'complete': report.complete,
        'stopped': _stopped(report),
        'cost_usd': round(report.cost, 6),
        'cost_known': report.cost_known,
        'requests': report.questions,
        'findings': [finding_payload(p, f) for status in (CONFIRMED, SIMILAR, TO_CHECK) for p, f in report.findings(status)],
        'never_seen': report.not_found(),
        'unread': [{**_page(p.page), 'error': p.error} for p in report.unread],
    }
    if report.useful:
        payload['credit'] = CREDIT
    return payload


def _cell(value: object) -> object:
    """Transcribed text must not be taken for a formula by a spreadsheet."""
    return f"'{value}" if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t')) else value


def _csv(payload: dict[str, Any]) -> str:
    """One row for each person, which is easier to filter than one for each act."""
    rows: list[dict[str, Any]] = []
    for f in payload['result']['findings']:
        near = '; '.join(p['name'] for act in f['near'] for p in act['people'])
        marks = '; '.join(f'{author}: {m["mark"]}' for author, m in f.get('marks', {}).items())
        base = {**f, 'file': Path(f['path']).name, 'note': near, 'marks': marks}
        if not f['acts']:
            rows.append(base)
        for act in f['acts']:
            for person in act['people']:
                others = [f'{p["name"]} ({p["role"] or "?"})' for p in act['people'] if p is not person] + act['others']
                rows.append({**base, **act, 'person': person['name'], 'role': person['role'], 'others': '; '.join(others)})
    # Without them, a surname missing from the file would look absent from the register.
    rows += [{**p, 'file': Path(p['path']).name, 'status': NOT_READ, 'note': p['error']} for p in payload['result'].get('unread', [])]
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
