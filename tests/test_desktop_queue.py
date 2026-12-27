"""Jobs of the desktop app that wait for each other."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import pytest

from antenati import library
from antenati.desktop import searches
from antenati.desktop.queue import Queue, Task
from antenati.desktop.searches import Searches
from antenati.errors import InputError
from antenati.search import PageResult, Report


def wait_until_free(queue: Queue) -> None:
    deadline = time.monotonic() + 5
    while queue.busy:
        assert time.monotonic() < deadline
        time.sleep(0.005)


def test_one_at_a_time_in_order() -> None:
    queue, go, order = Queue(), threading.Event(), []

    def work(job: dict[str, Any]) -> str:
        go.wait(5)
        order.append(job['title'])
        return 'done'

    queue.add(Task('first', work), Task('second', work))
    queue.add(Task('third', work))
    state = queue.state()
    assert state and state['title'] == 'first' and state['batch'] == {'at': 1, 'of': 3} and [w['title'] for w in state['waiting']] == ['second', 'third']
    go.set()
    wait_until_free(queue)
    assert order == ['first', 'second', 'third']
    ended = queue.ended_since(0)
    assert [j['batch']['at'] for j in ended] == [1, 2, 3] and queue.ended_since(ended[1]['started']) == [ended[2]]
    queue.add(Task('later', work))
    wait_until_free(queue)
    assert queue.ended_since(0)[-1]['batch'] == {'at': 1, 'of': 1}


def test_a_failure_does_not_stop_the_others_but_the_user_does() -> None:
    queue, go = Queue(), threading.Event()

    def fail(_job: dict[str, Any]) -> str:
        raise OSError('disk')

    queue.add(Task('broken', fail), Task('good', lambda _job: 'done'))
    wait_until_free(queue)
    assert [j['state'] for j in queue.ended_since(0)] == ['failed', 'done']

    def patient(job: dict[str, Any]) -> str:
        go.wait(5)
        return 'cancelled' if job['stopping'] else 'done'

    queue.add(Task('stopped', patient, 'r1'), Task('never', patient, 'r2'), Task('nor this', patient, 'r3'))
    queue.cancel()
    queue.drop_waiting()  # as a search does when it finds that it was stopped
    go.set()
    wait_until_free(queue)
    assert [j['title'] for j in queue.ended_since(0)] == ['broken', 'good', 'stopped']
    assert queue.ended_since(0)[-1]['left'] == ['r2', 'r3']  # the page offers to go on with them


def some_registers(tmp_path: Path, *names: str) -> list[str]:
    ids = []
    for name in names:
        folder = tmp_path / name
        folder.mkdir()
        (folder / 'pag-1.jpg').touch()
        library.remember(folder)
        ids.append(library.register_id(folder))
    return ids


def test_one_consent_and_one_spending_limit_for_many_registers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = some_registers(tmp_path, 'a', 'b', 'c')
    limits = []

    def search(_pages, surnames, _engine, _recipe, max_cost, **_options):
        limits.append(round(max_cost, 2))
        report = Report(list(surnames), cost=0.2)
        report.stopped = 'spending_limit' if len(limits) == 2 else None
        return report

    monkeypatch.setattr(searches, 'search', search)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'x')
    queue = Searches()
    plan = queue.plan(ids, ['Rossi'], 'openrouter')
    assert plan['registers'] == 3 and plan['pages'] == 3
    queue.start(plan['id'], max_cost=0.5)
    wait_until_free(queue)
    assert limits == [0.5, 0.3]  # the third is not sent once the limit is reached
    assert library.results(tmp_path / 'c')['unfinished']  # and it says so
    (tmp_path / 'a' / 'pag-1.jpg').unlink()
    (tmp_path / 'b' / 'pag-1.jpg').unlink()
    (tmp_path / 'a').rmdir()
    plan = queue.plan(ids, ['Neri'], 'openrouter')
    assert (plan['left_out'], plan['unreadable'], plan['pages']) == (1, 1, 1)


class Reading:
    """In place of the real search: it waits for `go`, and reads every page for ten cents."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.go, self.sent = threading.Event(), []
        monkeypatch.setattr(searches, 'search', self)
        monkeypatch.setenv('OPENROUTER_API_KEY', 'x')

    def __call__(self, pages, surnames, _engine, _recipe, max_cost, on_page, cancel, **_options):
        self.go.wait(5)
        report = Report(list(surnames))
        for page in pages:
            if report.cost >= max_cost:
                report.stopped = 'spending_limit'
                break
            self.sent.append((page.path.parent.name, page.path.name, surnames[0]))
            report.cost += 0.1
            report.pages.append(PageResult(page, [], True))
            on_page(report.pages[-1], report)
        return report


def test_only_the_pages_the_user_agreed_to_are_sent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids, reading, queue = some_registers(tmp_path, 'a', 'b'), Reading(monkeypatch), Searches()
    plan = queue.plan(ids, ['Rossi'], 'openrouter')
    (tmp_path / 'a' / 'pag-2.jpg').touch()  # between the plan and the consent
    queue.start(plan['id'], max_cost=1)
    (tmp_path / 'b' / 'pag-2.jpg').touch()  # while it waits for its turn
    reading.go.set()
    wait_until_free(queue)
    assert reading.sent == [('a', 'pag-1.jpg', 'Rossi'), ('b', 'pag-1.jpg', 'Rossi')]


def test_a_search_that_cannot_be_saved_does_not_go_on_spending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids, reading, queue = some_registers(tmp_path, 'a', 'b', 'c'), Reading(monkeypatch), Searches()

    def full(*_args: Any) -> None:
        raise OSError('disk full')

    queue.start(queue.plan(ids, ['Rossi'], 'openrouter')['id'], max_cost=1)
    monkeypatch.setattr(library, 'save_search', full)
    reading.go.set()
    wait_until_free(queue)
    assert len(reading.sent) == 1 and queue.job['state'] == 'failed' and queue.job['left'] == ids[1:]


def test_one_request_that_stops_leaves_the_others_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids, reading, queue = some_registers(tmp_path, 'a', 'b'), Reading(monkeypatch), Searches()
    queue.start(queue.plan(ids, ['Rossi'], 'openrouter')['id'], max_cost=0)
    queue.start(queue.plan(ids, ['Neri'], 'openrouter')['id'], max_cost=1)
    reading.go.set()
    wait_until_free(queue)
    assert [name for _folder, _page, name in reading.sent] == ['Neri', 'Neri']


def test_a_register_taken_off_the_list_is_not_sent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids, reading, queue = some_registers(tmp_path, 'a', 'b'), Reading(monkeypatch), Searches()
    queue.start(queue.plan(ids, ['Rossi'], 'openrouter')['id'], max_cost=1)
    with pytest.raises(InputError):
        queue.drop_register(ids[0])  # it is being read now
    queue.drop_register(ids[1])
    reading.go.set()
    wait_until_free(queue)
    assert [folder for folder, *_ in reading.sent] == ['a'] and queue.job['batch'] == {'at': 1, 'of': 1}
