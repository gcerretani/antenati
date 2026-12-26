# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rich terminal presentation for the search commands."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from rich import box
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table
from rich.text import Text

from antenati import __support__
from antenati.cli_ui import console, symbol
from antenati.i18n import _
from antenati.search import CANCELLED, CONFIRMED, SIMILAR, SPENDING_LIMIT, TO_CHECK, Finding, PageResult, Reader, Report
from antenati.search.catalogue import Model
from antenati.search.cli_tools import quota_limit
from antenati.search.reading import by_act

OnPage = Callable[[PageResult, Report], None]


def _printable(text: object) -> str:
    """Text written by a model must not carry control sequences to the terminal."""
    return ''.join(c if c.isprintable() else ' ' for c in str(text))


def _usd(value: float) -> str:
    return f'{value:.2f} USD' if value == 0 or value >= 0.01 else f'{value:.4f} USD'


def _person(record: dict[str, Any]) -> str:
    role = record.get('role')
    return _printable(f'{record.get("person")} ({role})' if role else record.get('person'))


def act_text(act: list[dict[str, Any]]) -> Text:
    """Who bears the surname, then the act: ``Anna Rossi (sposa), Ugo Rossi (padre) · matrimonio, 6 maggio 1847``."""
    first = act[0]
    out = Text(', '.join(_person(r) for r in act), style='bold')
    number = first.get('number') and _('no. {number}', number=first['number'])
    if details := ', '.join(str(x) for x in (first.get('event'), first.get('date'), number) if x):
        out.append(f' {symbol("·", "-")} {_printable(details)}', style='not bold')
    return out


def _others(act: list[dict[str, Any]]) -> str:
    """The other people named, without those already shown as bearing the surname."""
    shown = [f'{r.get("person")} ({r.get("role") or "?"})' for r in act]
    others = list(act[0].get('others') or [])
    for person in shown:
        if person in others:
            others.remove(person)
    return _printable(', '.join(others))


def _cost_text(reader: Reader, pages: int) -> str:
    if reader.local:
        return _('none: the models run on this computer')
    if reader.uses_account:
        if variable := reader.billed_to:
            return _('charged to your API account, because {name} is set', name=variable)
        return _('no price per page: it uses the quota of your subscription, and pauses at {limit}', limit=f'{quota_limit():.0%}')
    recipe = reader.recipe
    if recipe.usd_per_page is None or recipe.usd_per_reading is None:
        return _('unknown for this model')
    return _(
        'about {search} to search, plus {reading} for each page to read again',
        search=_usd(recipe.usd_per_page * pages),
        reading=_usd(recipe.usd_per_reading),
    )


def render_plan(reader: Reader, surnames: list[str], pages: int, max_cost: float) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_column(no_wrap=True, style='dim')
    table.add_column(ratio=1)
    models = ', '.join(m.split('-cli/')[-1] for m in reader.recipe.models)
    table.add_row(_('Pages'), str(pages))
    table.add_row(_('Surnames'), Text(', '.join(surnames)))
    table.add_row(_('Read by'), Text(f'{reader.service} ({models})'))
    if reader.recipient:
        table.add_row(_('Sent to'), Text(_('{recipient}: the page images leave this computer', recipient=reader.recipient), style='yellow'))
    else:
        table.add_row(_('Sent to'), _('nobody: the pages stay on this computer'))
    table.add_row(_('Cost'), Text(_cost_text(reader, pages), style='yellow' if reader.billed_to else ''))
    if not reader.local and (not reader.uses_account or reader.billed_to):
        table.add_row(_('Spending limit'), _usd(max_cost))
    if not reader.recipe.measured:
        table.add_row(_('Warning'), Text(_('this model was never measured: it may miss more names'), style='yellow'))
    console.print(Panel(table, title=Text(_('Surname search'), style='bold cyan'), border_style='cyan', padding=(0, 1)))


@contextmanager
def progress(total: int, *, enabled: bool = True) -> Iterator[OnPage | None]:
    """A progress bar; confirmed surnames are shown as they are found."""
    if not enabled:
        yield None
        return
    columns = (SpinnerColumn('dots'), TextColumn('{task.description}'), BarColumn(), MofNCompleteColumn(), TextColumn('{task.fields[cost]}'))
    with Progress(*columns, TimeElapsedColumn(), console=console) as bar:
        task = bar.add_task(_('Searching'), total=total, cost='')

        def on_page(result: PageResult, report: Report) -> None:
            for f in result.findings:
                if f.status == CONFIRMED:
                    line = Text(f'{symbol("✓", "OK")} ', style='green')
                    line.append(_('{surname}, page {page}', surname=f.surname, page=result.page.number), style='bold')
                    line.append(': ').append(act_text(by_act(f.records)[0]))
                    console.print(line)
            bar.update(task, advance=1, cost=_usd(report.cost) if report.cost else '')

        yield on_page


def _details(result: PageResult, finding: Finding) -> Text:
    out = Text()
    if finding.records:
        for act in by_act(finding.records):
            out.append('\n' if out else '').append(act_text(act))
            if others := _others(act):
                out.append('\n  ' + _('with {people}', people=others), style='dim')
        return out
    if not finding.read:
        out.append(_('seen as "{text}", not read again', text=_printable(finding.written_as)))
    elif result.blank:
        out.append(_('seen as "{text}", perhaps a cover', text=_printable(finding.written_as)))
    else:
        out.append(_('seen as "{text}", not found when reading again', text=_printable(finding.written_as)))
    for act in by_act(finding.near):
        out.append('\n  ' + _('close reading: {text}', text=act_text(act).plain), style='dim')
    return out


def _render_findings(report: Report, status: str, title: str, style: str) -> None:
    found = report.findings(status)
    if not found:
        return
    console.print()
    console.print(Text(f'{title} ({len(found)})', style=f'bold {style}'))
    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column(_('Surname'), style='bold')
    table.add_column(_('Page'), justify='right')
    table.add_column(_('File'), overflow='fold')
    table.add_column(_('What was read'), overflow='fold', ratio=1)
    for result, finding in found:
        table.add_row(Text(finding.surname), str(result.page.number), Text(result.page.path.name), _details(result, finding))
    console.print(table)


def _numbers(results: list[PageResult]) -> str:
    """``3-5,9``: the notation accepted by --pages."""
    ranges: list[list[int]] = []
    for number in sorted(r.page.number for r in results):
        if ranges and ranges[-1][1] == number - 1:
            ranges[-1][1] = number
        else:
            ranges.append([number, number])
    return ','.join(str(a) if a == b else f'{a}-{b}' for a, b in ranges)


def render_report(report: Report) -> None:
    _render_findings(report, CONFIRMED, _('Confirmed'), 'green')
    _render_findings(report, SIMILAR, _('Similar readings, perhaps another surname'), 'yellow')
    _render_findings(report, TO_CHECK, _('To check by eye'), 'yellow')
    console.print()
    read = len(report.pages) - len(report.unread)
    if read and (missing := report.not_found()):
        names = ', '.join(missing)
        console.print(Text(_('Pages read: {count}. Never seen: {names}. They may have been missed.', count=read, names=names)))
    if report.stopped:
        reasons = {CANCELLED: _('Cancelled by user.'), SPENDING_LIMIT: _('Spending limit reached: raise it with --max-cost.')}
        console.print(Text(_('Search stopped: {reason}', reason=reasons.get(report.stopped, _printable(report.stopped))), style='bold yellow'))
    if report.unread:
        console.print(Text(_('Pages NOT read ({count}): {pages}', count=len(report.unread), pages=_numbers(report.unread)), style='bold red'))
        error = next((p.error for p in report.unread if p.error and p.error != report.stopped), None)
        if error:
            console.print(Text('  ' + _printable(error), style='dim'))
    if not report.complete:
        console.print(Text(_('Run the same command again to complete the search: the answers already received are not paid for twice.')))
    cost = _usd(report.cost) if report.cost_known else _('at least {cost}: the service does not report every price', cost=_usd(report.cost))
    console.print(Text(_('Spent: {cost}', cost=cost), style='dim'))


def render_saved(path: Path) -> None:
    console.print(Text(_('Results saved to {path}', path=path)))


def render_support(report: Report) -> None:
    """Only after finding something, and never a condition for anything."""
    if not report.findings(CONFIRMED) and not report.findings(SIMILAR):
        return
    line = Text(f'{symbol("♥", "<3")} ', style='red')
    line.append(f'{_("Was it useful? Support the project")}: ', style='dim')
    line.append(__support__, style=f'cyan underline link {__support__}')
    console.print(line)


def render_models(service: str, models: list[Model]) -> None:
    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column('--with', style='bold', no_wrap=True)
    table.add_column(_('Model'))
    table.add_column('')
    for model in models:
        table.add_row(Text(f'{service}:{model.name}'), Text(_printable(model.description)), Text(_('used by default') if model.default else '', style='green'))
    console.print(table)
    if service == 'ollama':
        console.print(Text(_('Choose a model that can read images.'), style='dim'))
