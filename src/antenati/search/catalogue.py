# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The models each service offers, asked to the service itself. No page is sent and no model is run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from . import cli_tools
from .engines import SERVICES
from .recipes import RECIPES

TIMEOUT = 40  # seconds


@dataclass(frozen=True)
class Model:
    name: str  # what to write after the colon in SERVICE:MODEL
    description: str = ''
    default: bool = False  # one of those used when no model is given


def _claude() -> list[Model]:
    answer = cli_tools.talk(
        'claude',
        cli_tools.CLAUDE_ARGUMENTS,
        [{'type': 'control_request', 'request_id': '1', 'request': {'subtype': 'initialize'}}],
        lambda d: d.get('type') == 'control_response',
    )
    return [Model(m['value'], str(m.get('resolvedModel') or m.get('displayName') or '')) for m in answer['response']['response']['models']]


def _codex() -> list[Model]:
    answer = cli_tools.talk(
        'codex',
        ['app-server'],
        [*cli_tools.CODEX_HANDSHAKE, {'id': 2, 'method': 'model/list', 'params': {}}],
        lambda d: d.get('id') == 2,
    )
    models = answer['result']['data']
    return [Model(m.get('model') or m['id'], str(m.get('displayName') or '')) for m in models if 'image' in m.get('inputModalities', ['image'])]


def _get(url: str) -> list[dict[str, Any]]:
    response = requests.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()['data'] or []


def _openrouter() -> list[Model]:
    models = _get(f'{SERVICES["openrouter"]}/models')
    readers = (m for m in models if 'image' in (m.get('architecture') or {}).get('input_modalities', []) and not m['id'].endswith(':batch'))
    return sorted((Model(m['id'], str(m.get('name') or '')) for m in readers), key=lambda m: m.name)


def _ollama() -> list[Model]:
    return sorted((Model(m['id']) for m in _get(f'{SERVICES["ollama"]}/models')), key=lambda m: m.name)


def list_models(service: str) -> list[Model]:
    """Raises ValueError if the service cannot be reached or answers something unexpected."""
    sources = {'claude': _claude, 'codex': _codex, 'openrouter': _openrouter, 'ollama': _ollama}
    if service not in sources:
        raise ValueError(f'unknown service {service!r}: choose one of {", ".join(sources)}')
    try:
        models = sources[service]()
    except cli_tools.CliError as e:
        raise ValueError(str(e)) from e
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f'cannot get the list of models from {service} ({type(e).__name__})') from e
    recipe = RECIPES.get(service)
    used = {m.split('-cli/')[-1] for m in recipe.models} if recipe else set()
    return [Model(m.name, m.description, m.name in used) for m in models]
