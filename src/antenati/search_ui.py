# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rich terminal presentation for the search commands."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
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
from antenati.search import CONFIRMED, SIMILAR, TO_CHECK, PageResult, Reader, Report
from antenati.search.catalogue import Model
from antenati.search.cli_tools import quota_limit
from antenati.search.pages import page_ranges
from antenati.search.reading import by_act

OnPage = Callable[[PageResult, Report], None]


def _printable(text: object) -> str:
    """Text written by a model must not carry control sequences to the terminal."""
    return ''.join(c if c.isprintable() else ' ' for c in str(text))


def _usd(value: float) -> str:
    return f'{value:.2f} USD' if value == 0 or value >= 0.01 else f'{value:.4f} USD'


def _when(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime('%d/%m %H:%M') if iso else '?'


def act_text(act: dict[str, Any]) -> Text:
    """Who bears the surname, then the act: ``Anna Rossi (sposa), Ugo Rossi (padre) · matrimonio, 6 maggio 1847``."""
    people = (f'{p["name"]} ({p["role"]})' if p.get('role') else str(p['name']) for p in act['people'])
    out = Text(_printable(', '.join(people)), style='bold')
    number = act.get('number') and _('no. {number}', number=act['number'])
    if details := ', '.join(str(x) for x in (act.get('event'), act.get('date'), number) if x):
        out.append(f' {symbol("·", "-")} {_printable(details)}', style='not bold')
    return out


def _cost_text(reader: Reader, pages: int, *, quick: bool, locate: bool) -> str:
    if reader.local:
        return _('none: the models run on this computer')
    if reader.uses_account:
        if variable := reader.billed_to:
            return _('charged to your API account, because {name} is set', name=variable)
        return _('no price per page: it uses the quota of your subscription, and pauses at {limit}', limit=f'{quota_limit():.0%}')
    recipe = reader.recipe
    flagged = recipe.usd_per_flagged_page(quick=quick, locate=locate)
    if recipe.usd_per_page is None or flagged is None:
        return _('unknown for this model')
    if quick:
        return _('about {search}', search=_usd(recipe.usd_per_page * pages))
    return _(
        'about {search} to search, plus {reading} for each page to read again',
        search=_usd(recipe.usd_per_page * pages),
        reading=_usd(flagged),
    )


def render_plan(reader: Reader, surnames: list[str], pages: int, max_cost: float, *, quick: bool = False, locate: bool = False) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_column(no_wrap=True, style='dim')
    table.add_column(ratio=1)
    models = ', '.join(m.split('-cli/')[-1] for m in reader.recipe.models_for(quick=quick, locate=locate))
    table.add_row(_('Pages'), str(pages))
    table.add_row(_('Surnames'), Text(', '.join(surnames)))
    table.add_row(_('Read by'), Text(f'{reader.service} ({models})'))
    if quick:
        table.add_row(_('Search'), _('quick: flagged pages are not read again'))
    if reader.recipient:
        table.add_row(_('Sent to'), Text(_('{recipient}: the page images leave this computer', recipient=reader.recipient), style='yellow'))
    else:
        table.add_row(_('Sent to'), _('nobody: the pages stay on this computer'))
    table.add_row(_('Cost'), Text(_cost_text(reader, pages, quick=quick, locate=locate), style='yellow' if reader.billed_to else ''))
    if reader.spending_limit:
        table.add_row(_('Spending limit'), _usd(max_cost))
    elif reader.billed_to:
        table.add_row(_('Spending limit'), Text(_('none: this service does not say how much it charges'), style='yellow'))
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


def _details(finding: dict[str, Any]) -> Text:
    out = Text()
    seen = _printable(finding['written_as'])
    for act in finding['acts']:
        out.append('\n' if out else '').append(act_text(act))
        if act['others']:
            out.append('\n  ' + _('with {people}', people=_printable(', '.join(act['others']))), style='dim')
    if not finding['acts']:
        if not finding['reread']:
            out.append(_('seen as "{text}", not read again', text=seen))
        elif finding['maybe_blank']:
            out.append(_('seen as "{text}", perhaps a cover', text=seen))
        else:
            out.append(_('seen as "{text}", not found when reading again', text=seen))
        for act in finding['near']:
            out.append('\n  ' + _('close reading: {text}', text=act_text(act).plain), style='dim')
    for author, mark in finding.get('marks', {}).items():
        out.append('\n').append(mark_text(author, mark))
    return out


def mark_text(author: str, mark: dict[str, Any]) -> Text:
    names = {'yes': _('it is the right person'), 'no': _('not the right person'), 'later': _('to see again')}
    who = _('you') if author == 'user' else _('agent')
    note = f': {_printable(mark["note"])}' if mark.get('note') else ''
    return Text(f'{symbol("→", ">")} {names[mark["mark"]]} ({who}){note}', style={'yes': 'green', 'no': 'red', 'later': 'yellow'}[mark['mark']])


def render_findings(findings: list[dict[str, Any]]) -> None:
    titles = (
        (CONFIRMED, _('Confirmed'), 'green'),
        (SIMILAR, _('Similar readings, perhaps another surname'), 'yellow'),
        (TO_CHECK, _('To check by eye'), 'yellow'),
    )
    for status, title, style in titles:
        found = [f for f in findings if f['status'] == status]
        if not found:
            continue
        console.print()
        console.print(Text(f'{title} ({len(found)})', style=f'bold {style}'))
        table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
        table.add_column(_('Page'), justify='right')
        table.add_column('ID', overflow='fold')
        table.add_column(_('What was read'), overflow='fold', ratio=1)
        for f in found:
            table.add_row(str(f['page']), Text(_printable(f['id'])), _details(f))
        console.print(table)


def _render_never_seen(count: int | str, names: list[str]) -> None:
    console.print(Text(_('Pages read: {count}. Never seen: {names}. They may have been missed.', count=count, names=', '.join(names))))


def render_report(result: dict[str, Any], pages: int, *, quick: bool = False) -> None:
    """`result` as made by `report_payload`."""
    render_findings(result['findings'])
    console.print()
    unread = result['unread']
    if pages > len(unread) and result['never_seen']:
        _render_never_seen(pages - len(unread), result['never_seen'])
    if stopped := result['stopped']:
        reasons = {
            'cancelled': _('Cancelled by user.'),
            'spending_limit': _('Spending limit reached: raise it with --max-cost.'),
            'quota': _('subscription almost used up; it is renewed at {time}', time=_when(stopped['resume_at'])),
        }
        console.print(Text(_('Search stopped: {reason}', reason=reasons.get(stopped['code'], _printable(stopped['message']))), style='bold yellow'))
    if unread:
        console.print(Text(_('Pages NOT read ({count}): {pages}', count=len(unread), pages=page_ranges([p['page'] for p in unread])), style='bold red'))
        error = next((p['error'] for p in unread if p['error'] and not (stopped and p['error'] == stopped['message'])), None)
        if error:
            console.print(Text('  ' + _printable(error), style='dim'))
    if not result['complete']:
        console.print(Text(_('Run the same command again to complete the search: the answers already received are not paid for twice.')))
    elif quick and result['findings']:
        console.print(Text(_('To have the flagged pages read again, run the same command without --quick: this first look is not paid for twice.')))
    spent = _usd(result['cost_usd'])
    cost = spent if result['cost_known'] else _('at least {cost}: the service does not report every price', cost=spent)
    console.print(Text(_('Spent: {cost}', cost=cost), style='dim'))


def render_results(result: dict[str, Any]) -> None:
    """`result` as made by `library.results`."""
    render_findings(result['findings'])
    console.print()
    by_pages: dict[str, list[str]] = {}
    for name in result['never_seen']:
        by_pages.setdefault(result['pages_read'][name], []).append(name)
    for pages, names in by_pages.items():
        _render_never_seen(pages, names)
    if not result['findings']:
        console.print(Text(_('No results to show.')))


def render_registers(registers: list[dict[str, Any]]) -> None:
    if not registers:
        console.print(Text(_('No registers yet: download one with "antenati URL", or search a folder of images.')))
        return
    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column(_('Register'), overflow='fold', ratio=1)
    table.add_column(_('Pages'), justify='right')
    table.add_column(_('Surnames'), overflow='fold')
    table.add_column(_('Results'), overflow='fold')
    for r in registers:
        title = Text(r['title'], style='bold')
        title.append('\n' + r['folder'], style='not bold dim' if r['exists'] else 'not bold red')
        if not r['exists']:
            title.append(' ' + _('(folder not found)'), style='not bold red')
        counts = _counts(r)
        table.add_row(title, str(r['pages']), Text(', '.join(r['surnames'])), Text(counts if r['surnames'] else ''))
    console.print(table)


def render_many(registers: list[tuple[str, int]], read: int, missing: int, unreadable: list[str]) -> None:
    """What a search in many registers would send, register by register."""
    for title, pages in registers:
        console.print(Text(f'{title}: ').append(_('{count} pages', count=pages), style='dim'))
    if not registers and (read or not (missing or unreadable)):
        console.print(Text(_('Nothing to send: these pages were already read for these surnames.')))
    elif read:
        console.print(Text(_('Already read, and left out: {count}', count=read), style='dim'))
    if missing:
        console.print(Text(_('Left out, because their folder is missing: {count}', count=missing), style='yellow'))
    if unreadable:
        console.print(Text(_('Left out, because their images cannot be read: {titles}', titles='; '.join(unreadable)), style='yellow'))


def _counts(r: dict[str, Any]) -> str:
    return _('{confirmed} confirmed, {similar} similar, {to_check} to check', **{k: r[k] for k in (CONFIRMED, SIMILAR, TO_CHECK)})


def render_surnames(surnames: list[dict[str, Any]]) -> None:
    if not surnames:
        console.print(Text(_('No surname searched for yet.')))
    for s in surnames:
        total = {k: sum(r[k] for r in s['registers']) for k in (CONFIRMED, SIMILAR, TO_CHECK)}
        about = _('{registers} registers: {counts}', registers=len(s['registers']), counts=_counts(total))
        console.print(Text(s['surname'], style='bold').append(f'  {about}', style='not bold'))


def render_surname(result: dict[str, Any]) -> None:
    console.print(Text(result['surname'], style='bold'))
    groups = {'found': _('Found'), 'not_seen': _('Not seen'), 'partly_read': _('Read in part, not seen'), 'never_searched': _('Never searched for')}
    for key, title in groups.items():
        if rows := result[key]:
            console.print(Text(f'\n{title} ({len(rows)})', style='bold'))
        for r in rows:
            line = Text(f'  {r["title"]}').append(f'  {_counts(r)}' if key == 'found' else '', style='green')
            console.print(line.append(f'\n    {r["folder"]}', style='dim'), soft_wrap=True)  # a path must stay whole


def render_check(state: dict[str, Any]) -> None:
    ready = state['ready']
    line = Text(f'{symbol("✓", "OK")} ' if ready else f'{symbol("✗", "X")} ', style='green' if ready else 'red')
    line.append(f'{state["service"]}: ', style='bold').append(_('ready') if ready else _('not ready'))
    console.print(line)
    if state.get('hint'):
        console.print(Text('  ' + _printable(state['hint'])))
    if state.get('billed_to'):
        console.print(Text('  ' + _('charged to your API account, because {name} is set', name=state['billed_to']), style='yellow'))
    for w in state.get('quota') or []:
        console.print(Text('  ' + _('quota used: {used}, renewed at {time}', used=f'{w["used"]:.0%}', time=_when(w['resets_at'])), style='dim'))
    if state.get('credit_usd') is not None:
        console.print(Text('  ' + _('credit left: {cost}', cost=_usd(state['credit_usd'])), style='dim'))


def render_saved(path: Path) -> None:
    console.print(Text(_('Results saved to {path}', path=path)), soft_wrap=True)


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
