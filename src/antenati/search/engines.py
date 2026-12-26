# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where questions to the models go: any OpenAI-compatible service, or a command-line tool already signed in.

Models are plain strings. `claude-cli/...` and `codex-cli/...` use those tools; every other name is sent as it is to
the configured service: OpenRouter, or a server on this computer.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests

from . import cli_tools

logger = logging.getLogger(__name__)

OPENROUTER = 'https://openrouter.ai/api/v1'
SERVICES = {
    'openrouter': OPENROUTER,
    'ollama': 'http://localhost:11434/v1',
}
_LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1'}
_RETRY = {429, 500, 502, 503, 504, 529}
ATTEMPTS = 5


class EngineError(Exception):
    """One question failed; other pages may still work. `cost` is what the useless answer cost, None if unknown."""

    def __init__(self, message: str, cost: float | None = 0.0):
        super().__init__(message)
        self.cost = cost


class FatalEngineError(EngineError):
    """Every further question would fail too: wrong key, no credit, unknown model, missing tool."""


class QuotaReached(FatalEngineError):
    """The subscription is almost used up, and the caller chose not to wait."""

    def __init__(self, message: str, resume_at: float):
        super().__init__(message)
        self.resume_at = resume_at


class Cancelled(EngineError):
    pass


@dataclass(frozen=True)
class Answer:
    data: dict[str, Any]
    cost: float | None  # USD; None when the service does not say
    tokens_in: int = 0
    tokens_out: int = 0
    model: str | None = None  # the model that really answered
    cached: bool = False


@dataclass(frozen=True)
class Question:
    model: str
    system: str
    text: str
    images: tuple[bytes, ...]  # JPEG
    schema: dict[str, Any]
    name: str
    max_tokens: int

    def key(self, where: str) -> str:
        parts = [
            where,
            self.model,
            self.system,
            self.text,
            json.dumps(self.schema, sort_keys=True),
            str(self.max_tokens),
            *(hashlib.sha256(i).hexdigest() for i in self.images),
        ]
        return hashlib.sha256('\0'.join(parts).encode()).hexdigest()


def is_cli_model(model: str) -> bool:
    return cli_tools.is_cli_model(model)


def parse_json(content: str) -> dict[str, Any]:
    text = content.strip()
    if m := re.search(r'```(?:json)?\s*(.*?)```', text, re.S):
        text = m.group(1).strip()
    for candidate in (text, text[text.find('{') : text.rfind('}') + 1]):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise EngineError(f'the model did not answer with valid JSON: {content[:200]!r}')


def _answer(data: dict[str, Any], *, free: bool = False) -> Answer:
    choices = data.get('choices') or [{}]
    choice = choices[0] or {}
    usage = data.get('usage') or {}
    cost = (0.0 if free else None) if usage.get('cost') is None else float(usage['cost'])
    if choice.get('finish_reason') == 'length' or choice.get('native_finish_reason') == 'MAX_TOKENS':
        raise EngineError('the answer was cut off: too many tokens', cost)
    try:
        content = parse_json((choice.get('message') or {}).get('content') or '')
    except EngineError as e:
        raise EngineError(str(e), cost) from None
    return Answer(content, cost, int(usage.get('prompt_tokens') or 0), int(usage.get('completion_tokens') or 0), data.get('model'))


def _data_url(jpeg: bytes) -> str:
    return 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode('ascii')


class ChatService:
    """An OpenAI-compatible chat service. The key is only ever sent to `base_url`."""

    def __init__(self, base_url: str = OPENROUTER, api_key: str | None = None, *, timeout: float = 300):
        url = urlsplit(base_url)
        local = url.hostname in _LOCAL_HOSTS
        if not url.hostname or url.scheme not in ('http', 'https') or url.username or url.query or url.fragment:
            raise ValueError(f'not a valid service address: {url.scheme}://{url.hostname or ""}')
        if url.scheme == 'http' and not local:
            raise ValueError('the service address must use https, unless it is on this computer')
        if api_key and api_key.startswith('sk-or-') and url.hostname != 'openrouter.ai':
            raise ValueError('this is an OpenRouter key: it must not be sent to another service')
        self.base_url = base_url.rstrip('/')
        self.local = local
        self._api_key = api_key
        self._timeout = timeout
        self._lock = threading.Lock()
        self._rejected: dict[str, set[str]] = {}  # parameters each model turned out not to accept
        self._catalogue: dict[str, set[str]] | None = None

    def __repr__(self) -> str:
        return f'ChatService({self.base_url!r})'

    def _supported(self, model: str) -> set[str] | None:
        """OpenRouter silently ignores unsupported parameters, so its public catalogue is consulted first."""
        if self.base_url != OPENROUTER:
            return None
        with self._lock:
            if self._catalogue is None:
                try:
                    r = requests.get(f'{OPENROUTER}/models', timeout=60)
                    r.raise_for_status()
                    self._catalogue = {m['id']: set(m.get('supported_parameters') or []) for m in r.json()['data']}
                except (requests.RequestException, ValueError, KeyError, TypeError) as e:
                    raise EngineError(f'cannot read the list of OpenRouter models: {type(e).__name__}') from e
        if model not in self._catalogue:
            raise FatalEngineError(f'OpenRouter has no model called {model}')
        return self._catalogue[model]

    def _payload(self, q: Question) -> dict[str, Any]:
        supported = self._supported(q.model)
        rejected = self._rejected.get(q.model, set())

        def can(parameter: str, listed_as: str | None = None) -> bool:
            return parameter not in rejected and (supported is None or (listed_as or parameter) in supported)

        text = q.text
        payload: dict[str, Any] = {'model': q.model}
        if can('temperature'):
            payload['temperature'] = 0
        if can('response_format', 'structured_outputs'):
            payload['response_format'] = {'type': 'json_schema', 'json_schema': {'name': q.name, 'strict': True, 'schema': q.schema}}
        else:  # the model must at least read the schema
            text += '\n\nRispondi solo con un oggetto JSON conforme a questo JSON Schema:\n' + json.dumps(q.schema)
            if supported is not None and 'response_format' in supported:
                payload['response_format'] = {'type': 'json_object'}
        # Low effort: with the default one, some models used up every token thinking and answered nothing.
        if supported is not None:
            if 'reasoning' in supported:
                payload['reasoning'] = {'effort': 'low'}
        elif can('reasoning_effort'):
            payload['reasoning_effort'] = 'low'
        payload['max_completion_tokens' if 'max_tokens' in rejected else 'max_tokens'] = q.max_tokens
        content: list[dict[str, Any]] = [{'type': 'text', 'text': text}]
        content += [{'type': 'image_url', 'image_url': {'url': _data_url(i)}} for i in q.images]
        payload['messages'] = [{'role': 'system', 'content': q.system}, {'role': 'user', 'content': content}]
        return payload

    def _learn(self, q: Question, payload: dict[str, Any], message: str, dropped: set[str]) -> bool:
        """After a 400, drop the parameter the service complains about. True if it is worth asking again."""
        for parameter in ('reasoning_effort', 'max_tokens', 'temperature', 'response_format'):
            words = (parameter, 'json_schema') if parameter == 'response_format' else (parameter,)
            if parameter in payload and parameter not in dropped and any(w in message for w in words):
                dropped.add(parameter)
                with self._lock:
                    self._rejected.setdefault(q.model, set()).add(parameter)
                return True
        return False

    def ask(self, q: Question, cancel: threading.Event) -> Answer:
        error = ''
        attempt = 0
        dropped: set[str] = set()
        while attempt < ATTEMPTS:
            payload = self._payload(q)
            headers = {'Authorization': f'Bearer {self._api_key}'} if self._api_key else {}
            pause = 2.0**attempt
            attempt += 1
            try:
                # Redirects are refused: neither key nor images may end up on another host.
                r = requests.post(f'{self.base_url}/chat/completions', headers=headers, json=payload, timeout=(15, self._timeout), allow_redirects=False)
            except requests.RequestException as e:
                error = f'cannot reach the service ({type(e).__name__})'
            else:
                error = self._message(r)
                if r.status_code == 200:
                    try:
                        data = r.json()
                    except ValueError:
                        data = None
                    if isinstance(data, dict) and not data.get('error'):
                        return _answer(data, free=self.local)
                elif r.status_code == 400 and self._learn(q, payload, error, dropped):
                    attempt -= 1  # not a failure: each parameter can be dropped only once
                    continue
                elif r.status_code == 402:
                    # Requests in flight reserve credit, freed when they end: worth a retry before giving up.
                    pause *= 5
                    if attempt == ATTEMPTS:
                        raise FatalEngineError(f'no credit left: {error}')
                elif r.status_code in (401, 404) or (r.status_code == 400 and 'api key' in error.lower()):
                    raise FatalEngineError(error)
                elif r.status_code not in _RETRY:
                    raise EngineError(error)
            if attempt < ATTEMPTS and cancel.wait(pause):
                raise Cancelled('cancelled')
        raise EngineError(error)

    def _message(self, r: requests.Response) -> str:
        text = r.text[:400]
        if self._api_key:
            text = text.replace(self._api_key, '***')
        return f'HTTP {r.status_code}: {text}'


class CommandLineTools:
    """Claude Code or Codex, signed in by the user: with a subscription there is no price per page."""

    def __init__(self, *, timeout: int = 300, wait: bool = True):
        self._timeout = timeout
        self._wait = wait

    def ask(self, q: Question, cancel: threading.Event) -> Answer:
        error = ''
        for pause in (3, 20, 0):  # the tool may vanish for a few seconds while it updates itself
            try:
                data = cli_tools.call(q.model, q.system, q.text, [_data_url(i) for i in q.images], q.schema, 'low', self._timeout, cancel, self._wait)
                return _answer(data)
            except cli_tools.QuotaReached as e:
                raise QuotaReached(str(e), e.resume_at) from e
            except cli_tools.CliError as e:
                error = str(e)
            if cancel.wait(pause):
                raise Cancelled('cancelled')
        raise FatalEngineError(error) if 'not found' in error else EngineError(error)


class Engine:
    """Sends each question to the right place and keeps every good answer on disk, so a rerun costs nothing.

    The answers contain transcriptions of the pages: `cache` should be a private folder of the user."""

    def __init__(self, service: ChatService | None = None, *, cache: Path | None = None, tools: CommandLineTools | None = None):
        self._service = service
        self._tools = tools or CommandLineTools()
        self._cache = cache

    def ask(self, q: Question, cancel: threading.Event | None = None) -> Answer:
        cancel = cancel or threading.Event()
        if cancel.is_set():
            raise Cancelled('cancelled')
        target: ChatService | CommandLineTools
        if is_cli_model(q.model):
            target, where = self._tools, 'command line'
        elif self._service is not None:
            target, where = self._service, self._service.base_url
        else:
            raise FatalEngineError(f'no service configured for the model {q.model}')
        path = self._cache / f'{q.key(where)}.json' if self._cache else None
        if path is not None:
            try:
                return replace(Answer(**json.loads(path.read_text(encoding='utf-8'))), cost=0.0, cached=True)
            except (OSError, ValueError, TypeError):
                pass
        answer = target.ask(q, cancel)
        if path is not None:
            self._store(path, answer)
        return answer

    @staticmethod
    def _store(path: Path, answer: Answer) -> None:
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            tmp = path.with_suffix(f'.{os.getpid()}-{threading.get_ident()}')
            tmp.write_text(json.dumps(answer.__dict__, ensure_ascii=False), encoding='utf-8')
            tmp.replace(path)
        except OSError as e:  # a full disk must not lose an answer already paid for
            logger.warning('Cannot save the answer: %s', e)
