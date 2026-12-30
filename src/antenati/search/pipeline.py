# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The search itself: screen every page, then have the flagged ones read again by a model that does not know the surnames.

A model asked "is Rossi here?" tends to say yes. So a surname is *confirmed* only when a blind transcription contains
it; a reading one letter away is only *similar*, and anything else that was flagged
stays *to check*, never discarded. A page that could not be read is reported as such: "not found" is only ever said of
pages that were really read.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Protocol

from antenati.errors import InputError

from . import images, prompts
from .engines import Answer, Cancelled, EngineError, FatalEngineError, Question, QuotaReached, is_cli_model
from .names import norm, phon, with_decoys
from .pages import Page
from .reading import match, near, parse_line
from .recipes import Recipe

MAX_SURNAMES_PER_QUESTION = 30
MAX_SIDE = 3072  # pixels; larger images cost more without being read better

# To point at a word, Claude counts pixels, and only up to the size at which it sees the image; the others use thousandths.
POINTING_SIDE, PIXEL_SIDE = 2000, 1568
MAX_PLACE = 0.3  # wider than this is a line, not a word

MAX_FAILURES = 8  # failed questions in a row before giving up: the service is down, or refuses everything

CANCELLED = 'cancelled'  # values of `Report.stopped`; any other text is the error that ended the search
SPENDING_LIMIT = 'spending limit reached'
QUOTA = 'subscription quota almost used up'

CONFIRMED = 'confirmed'
SIMILAR = 'similar'  # read again as a surname one letter away: a misreading, or another family
TO_CHECK = 'to_check'


class Asker(Protocol):
    def ask(self, q: Question, cancel: threading.Event | None = None) -> Answer: ...


@dataclass
class Finding:
    """A wanted surname on a page."""

    surname: str
    written_as: str
    sure: bool  # the screening was certain
    status: str = TO_CHECK
    records: list[dict[str, Any]] = field(default_factory=list)  # who it is: person, role, date, event, others
    near: list[dict[str, Any]] = field(default_factory=list)  # similar surnames read on the page
    confirmed_by: str | None = None
    read: bool = False  # at least one blind reading succeeded
    places: list[list[float]] = field(default_factory=list)  # [left, top, right, bottom] from 0 to 1: approximate


@dataclass
class PageResult:
    page: Page
    findings: list[Finding] = field(default_factory=list)
    complete: bool = False  # every screening model read the page
    blank: bool = False  # flagged, but the readers saw no record: often a cover
    error: str | None = None


@dataclass
class Report:
    surnames: list[str]
    pages: list[PageResult] = field(default_factory=list)
    cost: float = 0.0
    cost_known: bool = True  # False if some answer came without a price
    questions: int = 0  # really sent to a model, not answered by the cache
    stopped: str | None = None  # why the search ended early
    resume_at: float | None = None  # after QUOTA: when the quota is renewed
    quick: bool = False  # flagged pages were not read again

    @property
    def unread(self) -> list[PageResult]:
        return [p for p in self.pages if not p.complete]

    @property
    def complete(self) -> bool:
        """Every page was read, and every flagged one was read again."""
        return not self.unread and not any(p.error and f.status == TO_CHECK for p in self.pages for f in p.findings)

    def findings(self, status: str) -> list[tuple[PageResult, Finding]]:
        """Pages to look at first come first: more wanted surnames together, blank pages last."""
        found = [(p, f) for p in self.pages for f in p.findings if f.status == status]
        return sorted(found, key=lambda x: (x[0].blank, -sum(f.status == status for f in x[0].findings), x[0].page.number))

    @property
    def useful(self) -> bool:
        """Something was read twice, not only flagged at first glance."""
        return any(f.status in (CONFIRMED, SIMILAR) for p in self.pages for f in p.findings)

    def not_found(self) -> list[str]:
        """Surnames never flagged. Meaningful only for the pages read: see `unread`."""
        seen = {f.surname for p in self.pages for f in p.findings}
        return [s for s in self.surnames if s not in seen]


class _Stopped(Exception):
    pass


class _Search:
    def __init__(self, engine: Asker, recipe: Recipe, report: Report, max_cost: float | None, cancel: threading.Event, locate: bool = False):
        self.engine, self.recipe, self.report, self.max_cost = engine, recipe, report, max_cost
        self.pointer = recipe.locate if locate else None
        self.user_cancel = cancel
        self.lock = threading.Lock()
        self.failures = 0

    def stop(self, reason: str) -> None:
        with self.lock:
            self.report.stopped = self.report.stopped or reason

    def ask(self, model: str, text: str, jpeg: bytes, schema: dict[str, Any], name: str, max_tokens: int) -> dict[str, Any]:
        if self.user_cancel.is_set():
            self.stop(CANCELLED)
        with self.lock:
            if self.max_cost is not None and self.report.cost >= self.max_cost:
                self.report.stopped = self.report.stopped or SPENDING_LIMIT
            if self.report.stopped:
                raise _Stopped(self.report.stopped)
        try:
            a = self.engine.ask(Question(model, prompts.SYSTEM, text, (jpeg,), schema, name, max_tokens), self.user_cancel)
        except Cancelled:
            self.stop(CANCELLED)
            raise _Stopped(CANCELLED) from None
        except QuotaReached as e:
            self.report.resume_at = e.resume_at
            self.stop(QUOTA)
            raise _Stopped(QUOTA) from None
        except FatalEngineError as e:
            self.stop(str(e))
            raise _Stopped(str(e)) from e
        except EngineError as e:
            self.count(e.cost)
            with self.lock:
                self.failures += 1
                if self.failures >= MAX_FAILURES:
                    self.report.stopped = self.report.stopped or f'too many errors in a row; the last one: {e}'
            raise
        self.count(a.cost, a.cached)
        with self.lock:
            self.failures = 0
        return a.data

    def count(self, cost: float | None, cached: bool = False) -> None:
        with self.lock:
            self.report.questions += not cached
            if cost is None:
                self.report.cost_known = False
            else:
                self.report.cost += cost

    def screen(self, model: str, page: Page, jpeg: bytes) -> list[Finding]:
        surnames = self.report.surnames
        asked = with_decoys(surnames, page.path.name) if self.recipe.decoys and not is_cli_model(model) else surnames
        wanted = {norm(s): s for s in surnames}
        out = []
        for i in range(0, len(asked), MAX_SURNAMES_PER_QUESTION):
            text = prompts.SEARCH_COMPACT_INSTRUCTIONS.format(targets=', '.join(asked[i : i + MAX_SURNAMES_PER_QUESTION]))
            data = self.ask(model, text, jpeg, prompts.SEARCH_COMPACT_SCHEMA, 'search_compact', 4000)
            if not isinstance(data.get('found'), list):
                raise EngineError(f'{model}: unexpected answer')
            for f in data['found']:
                if isinstance(f, dict) and (s := wanted.get(norm(str(f.get('query') or '')))):
                    out.append(Finding(s, str(f.get('written_as') or ''), f.get('status') == 'present'))
        return out

    def transcribe(self, model: str, page: Page, bands: int) -> list[dict[str, Any]]:
        """The model is not told what we are looking for."""
        records: list[dict[str, Any]] = []
        for jpeg in images.make_bands(images.load(page.path), bands, MAX_SIDE):
            data = self.ask(model, prompts.RECORDS_INSTRUCTIONS, jpeg, prompts.RECORDS_SCHEMA, 'records', 12000)
            if not isinstance(data.get('lines'), list):
                raise EngineError(f'{model}: unexpected answer')
            records += [parse_line(x) for x in data['lines'] if isinstance(x, str)]
        return records

    def verify(self, result: PageResult) -> None:
        r = self.recipe
        saw_records = False
        for model, bands in ((r.reader, r.read_bands), (r.second, r.second_bands)):
            todo = [f for f in result.findings if f.status == TO_CHECK]
            if not model or not todo:
                break
            try:
                records = self.transcribe(model, result.page, bands)
            except EngineError as e:  # the other reader may still succeed
                result.error = str(e)
                continue
            saw_records = saw_records or bool(records)
            for f in todo:
                f.read = True
                if exact := match(records, f.surname, tolerant=False):
                    f.records, f.status, f.confirmed_by, f.near = exact, CONFIRMED, model, []
                elif similar := match(records, f.surname):
                    f.records, f.status, f.near = similar, SIMILAR, []
                else:
                    f.near += [n for n in near(records, f.surname) if n not in f.near]
        result.blank = any(f.read for f in result.findings) and not saw_records

    def locate(self, model: str, result: PageResult) -> None:
        """Where the names are written: fills `places`, and changes nothing else."""
        image = images.load(result.page.path)
        pixels = 'claude' in model
        side = PIXEL_SIDE if pixels else POINTING_SIDE
        image.thumbnail((side, side))
        width, height = image.size if pixels else (1000, 1000)
        units = prompts.PLACES_PIXELS.format(width=width, height=height) if pixels else prompts.PLACES_PER_MILLE
        names = [f.surname + (f' (scritto {f.written_as})' if f.written_as and norm(f.written_as) != norm(f.surname) else '') for f in result.findings]
        text = prompts.PLACES_INSTRUCTIONS.format(names=', '.join(names), units=units)
        data = self.ask(model, text, images.encode(image, None), prompts.PLACES_SCHEMA, 'places', 4000)
        answers = data.get('places')
        for p in answers if isinstance(answers, list) else []:
            try:
                left, right = sorted((p['left'] / width, p['right'] / width))
                top, bottom = sorted((p['top'] / height, p['bottom'] / height))
                said = {norm(str(p['surname'])), norm(str(p['written_as']))}
            except (KeyError, TypeError):
                continue
            if left < 0 or top < 0 or right > 1 or bottom > 1 or not 0 < right - left <= MAX_PLACE or not 0 < bottom - top <= MAX_PLACE:
                continue
            for f in result.findings:
                if said & {norm(f.surname), norm(f.written_as)}:
                    f.places.append([round(x, 4) for x in (left, top, right, bottom)])
                    break

    def page(self, page: Page) -> PageResult:
        result = PageResult(page)
        best: dict[str, Finding] = {}
        try:
            jpeg = images.encode(images.load(page.path), MAX_SIDE)
            failed = None
            for model in filter(None, (self.recipe.search, self.recipe.search_also)):
                try:
                    found = self.screen(model, page, jpeg)
                except EngineError as e:  # keep what the other model sees, but the page does not count as read
                    failed = str(e)
                    continue
                for f in found:
                    if f.surname not in best or (f.sure and not best[f.surname].sure):
                        best[f.surname] = f
            result.complete, result.error = failed is None, failed
            result.findings = [best[s] for s in self.report.surnames if s in best]
            if result.findings and not self.report.quick:
                self.verify(result)
                if self.pointer and not result.blank:
                    with suppress(EngineError):  # only a help for the eye: if it fails, the results stand
                        self.locate(self.pointer, result)
        except _Stopped as e:
            result.error = str(e)
            result.findings = result.findings or [best[s] for s in self.report.surnames if s in best]
        except Exception as e:  # one bad image must not lose the pages already paid for
            result.error = f'{type(e).__name__}: {e}'
        return result


def clean_surnames(surnames: Iterable[str]) -> list[str]:
    """Trimmed and without duplicates. Raises ValueError for text that cannot be compared."""
    out: dict[str, str] = {}
    for s in (' '.join(x.split()) for x in surnames):
        if not s:
            continue
        if len(norm(s)) < 3 or not phon(s) or any(c in s for c in ',;{}"') or len(s) > 60:
            raise InputError('bad_surname', f'cannot search for {s!r}: write one surname of at least three letters, without the given name')
        out.setdefault(norm(s), s)
    if not out:
        raise InputError('bad_surname', 'no surname to search for')
    return list(out.values())


def search(
    pages: list[Page],
    surnames: Iterable[str],
    engine: Asker,
    recipe: Recipe,
    *,
    quick: bool = False,
    locate: bool = False,
    max_cost: float | None = None,
    workers: int = 4,
    cancel: threading.Event | None = None,
    on_page: Callable[[PageResult, Report], None] | None = None,
) -> Report:
    """Search `pages` for `surnames`.

    `quick` stops after the first look: the same pages are flagged, but every finding stays *to check*. `locate` also asks
    where the names of the flagged pages are written; a quick search does not.

    `on_page(result, report)` is called from this thread as soon as each page is finished, with the report so far, so
    results can be shown while the search goes on. `max_cost` (USD) stops asking once reached: questions already in flight still count, so
    the final cost can exceed it slightly. It has no effect on services that do not report prices (`cost_known`)."""
    if workers < 1:
        raise ValueError('workers must be at least 1')
    report = Report(clean_surnames(surnames), quick=quick)
    job = _Search(engine, recipe, report, max_cost, cancel or threading.Event(), locate)
    with ThreadPoolExecutor(workers, thread_name_prefix='antenati-search') as pool:
        pending = {pool.submit(job.page, p) for p in pages}
        try:
            while pending:
                # The timeout lets Ctrl+C through: on Windows an endless wait cannot be interrupted.
                done, pending = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
                for future in done:
                    report.pages.append(future.result())
                    if on_page:
                        on_page(report.pages[-1], report)
        except BaseException:
            job.stop('interrupted')  # so the pages still queued end at once
            raise
    report.pages.sort(key=lambda r: r.page.number)
    return report


def locate(page: Page, names: Iterable[tuple[str, str]], engine: Asker, recipe: Recipe) -> dict[str, list[list[float]]]:
    """Where the names already found on one page are written: `names` are pairs of surname and `written_as`.

    A surname may come back without places. Raises InputError if the service does not answer."""
    result = PageResult(page, [Finding(surname, written, True) for surname, written in names])
    if not recipe.locate:
        raise InputError('cannot_locate', 'this service cannot point at names')
    try:
        _Search(engine, recipe, Report([f.surname for f in result.findings]), None, threading.Event()).locate(recipe.locate, result)
    except _Stopped as e:
        raise InputError('quota' if str(e) == QUOTA else 'service_failed', str(e)) from e
    except EngineError as e:
        raise InputError('service_failed', str(e)) from e
    return {f.surname: f.places for f in result.findings}
