# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Work done in the background, one job at a time: the others wait for their turn. Downloads and searches have one queue each."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from antenati.cli_json import error_code
from antenati.errors import InputError

logger = logging.getLogger(__name__)
KEPT = 500  # ended jobs that the page may still have to hear about


@dataclass
class Task:
    title: str
    work: Callable[[dict[str, Any]], str]  # does the job, writing in it how it goes, and answers how it ended: 'done', 'cancelled'…
    register: str | None = None
    request: str | None = None  # the jobs asked for together, with one consent, have the same one
    job: dict[str, Any] = field(default_factory=dict)  # what the job shows from the start, besides what is common to all


class Queue:
    """`job` is the one that runs, or the last that ended: a dictionary that the page shows, updated from another thread."""

    def __init__(self) -> None:
        self.job: dict[str, Any] | None = None
        self._ended: list[dict[str, Any]] = []
        self._waiting: list[Task] = []
        self._batch = {'at': 0, 'of': 0}  # third of five, since the queue was last empty
        self._lock = threading.RLock()

    @property
    def busy(self) -> bool:
        return bool(self.job and self.job['state'] == 'running')

    def add(self, *tasks: Task) -> None:
        with self._lock:
            if not self.busy:
                self._batch = {'at': 0, 'of': 0}
            self._batch['of'] += len(tasks)
            self._waiting.extend(tasks)
            if not self.busy:
                self._next()

    def _next(self) -> None:
        if not self._waiting:
            return
        task = self._waiting.pop(0)
        self._batch['at'] += 1
        started = max(time.time(), self.job['started'] + 0.001 if self.job else 0)  # it also tells one job from another
        self.job = {
            'state': 'running', 'started': started, 'title': task.title, 'register': task.register,
            'done': 0, 'total': 0, 'stopping': False, 'error': None, 'left': [], **task.job,
        }  # fmt: skip
        threading.Thread(target=self._run, args=(task, self.job), daemon=True, name='antenati-job').start()

    def _run(self, task: Task, job: dict[str, Any]) -> None:
        try:
            state = task.work(job)
        except Exception as e:
            logger.debug('%s', e, exc_info=True)
            job['error'] = {'code': error_code(e), 'message': str(e)}
            state = 'failed'
        with self._lock:  # from here on it is over, and the next one begins, in a single step
            job['state'] = state
            job['batch'] = dict(self._batch)
            self._ended = [*self._ended, job][-KEPT:]
            self._next()

    def drop_waiting(self, request: str | None = None) -> None:
        """Forget the jobs that wait, or only those of a request: the one that runs keeps their registers in `left`, to go on with them later."""
        with self._lock:
            dropped = [t for t in self._waiting if request is None or t.request == request]
            if self.busy and self.job:
                self.job['left'] += [t.register for t in dropped if t.register]  # it may be called more than once
            self._forget(dropped)

    def drop_register(self, register: str) -> None:
        """A register is about to leave the list, or to change place: nothing may be done with it any more."""
        with self._lock:
            if self.busy and self.job and self.job['register'] == register:
                raise InputError('busy', 'this register is being used')
            self._forget([t for t in self._waiting if t.register == register])

    def _forget(self, tasks: list[Task]) -> None:
        self._waiting = [t for t in self._waiting if t not in tasks]
        self._batch['of'] -= len(tasks)

    def finish(self, timeout: float) -> None:
        """Wait for the job that runs, such as after `cancel`: what is arriving was already paid for."""
        deadline = time.monotonic() + timeout
        while self.busy and time.monotonic() < deadline:
            time.sleep(0.05)

    def cancel(self) -> None:
        """Stop the job that runs and forget those that wait."""
        self.drop_waiting()
        if self.busy and self.job:
            self.job['stopping'] = True

    def state(self) -> dict[str, Any] | None:
        with self._lock:
            waiting = [{'title': t.title, 'register': t.register} for t in self._waiting]
            return {**self.job, 'batch': dict(self._batch), 'waiting': waiting} if self.job else None

    def ended_since(self, moment: float) -> list[dict[str, Any]]:
        """The jobs that ended and started after `moment`: the page may have missed them between two questions."""
        with self._lock:
            return [job for job in self._ended if job['started'] > moment]
