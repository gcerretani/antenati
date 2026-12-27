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
from antenati.search import Report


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


def test_one_consent_and_one_spending_limit_for_many_registers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = []
    for name in ('a', 'b', 'c'):
        folder = tmp_path / name
        folder.mkdir()
        (folder / 'pag-1.jpg').touch()
        library.remember(folder)
        ids.append(library.register_id(folder))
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
    queue.start(ids, ['Rossi'], 'openrouter', max_cost=0.5)
    wait_until_free(queue)
    assert limits == [0.5, 0.3]  # the third is not sent once the limit is reached
    assert library.results(tmp_path / 'c')['unfinished']  # and it says so
    (tmp_path / 'a' / 'pag-1.jpg').unlink()
    (tmp_path / 'a').rmdir()
    assert queue.plan(ids, ['Neri'], 'openrouter')['left_out'] == 1
