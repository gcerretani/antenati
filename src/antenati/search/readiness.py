# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Whether a service can be used now, and what is missing. No page is sent and no model is run."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

import requests

from antenati.errors import InputError

from . import cli_tools, keys
from .engines import OPENROUTER
from .recipes import KEY_VARIABLES, SERVICE_NAMES

TIMEOUT = 30  # seconds
INSTALL = {'claude': 'https://code.claude.com/docs/en/setup', 'codex': 'https://developers.openai.com/codex/cli', 'ollama': 'https://ollama.com/download'}
SIGN_IN = {'claude': (['auth', 'status'], 'claude auth login'), 'codex': (['login', 'status'], 'codex login')}


def sign_in(tool: str) -> None:
    """Open the sign-in of a program in a window of its own, where the user completes it. Only on Windows."""
    if tool not in SIGN_IN:
        raise InputError('unknown_service', f'{tool} has no sign-in')
    try:
        program = cli_tools.find(tool)
    except cli_tools.CliError as e:
        raise InputError('not_installed', str(e), f'Install it: {INSTALL[tool]}') from e
    if sys.platform != 'win32':
        raise InputError('no_terminal', f'Open a terminal and run: {SIGN_IN[tool][1]}')
    subprocess.Popen([program, *SIGN_IN[tool][1].split()[1:]], creationflags=subprocess.CREATE_NEW_CONSOLE)


def _signed_in(tool: str) -> bool:
    """The tools say it themselves; what else they print, such as the e-mail address, is ignored."""
    with tempfile.TemporaryDirectory(prefix='antenati-cli-', ignore_cleanup_errors=True) as folder:
        r = cli_tools.run([tool, *SIGN_IN[tool][0]], '', folder, TIMEOUT)
    if tool == 'claude':
        try:
            return bool(json.loads(r.stdout).get('loggedIn'))
        except (ValueError, AttributeError):
            pass
    return r.returncode == 0


def _tool(tool: str) -> dict[str, Any]:
    billed_to = cli_tools.billing_variable(tool, dict(os.environ))
    try:
        cli_tools.find(tool)
    except cli_tools.CliError:
        return {'ready': False, 'problem': 'install', 'hint': f'Install it: {INSTALL[tool]}'}
    if billed_to:
        return {'ready': True, 'billed_to': billed_to}
    with ThreadPoolExecutor(1) as pool:  # Codex takes some seconds for each question
        quota = pool.submit(cli_tools.read_codex_quota) if tool == 'codex' else None
        try:
            if not _signed_in(tool):
                return {'ready': False, 'problem': 'sign_in', 'hint': f'Sign in: {SIGN_IN[tool][1]}'}
        except cli_tools.CliError as e:
            return {'ready': False, 'problem': 'tool_failed', 'hint': str(e)}
        if quota:
            quota.result()
    windows = [
        {'used': w['utilization'], 'resets_at': datetime.fromtimestamp(w['resetsAt']).astimezone().isoformat(timespec='minutes')}
        for w in cli_tools.quota_windows(tool)
        if w['resetsAt'] > time.time()
    ]
    paused = cli_tools.quota_wait(tool) > 0
    state: dict[str, Any] = {'ready': not paused, 'quota': windows}
    if paused:
        state['problem'] = 'quota'
        state['hint'] = 'The subscription quota is almost used up: a search would wait until it is renewed'
    return state


def _openrouter(key: str | None) -> dict[str, Any]:
    if not key:
        return {'ready': False, 'problem': 'no_key', 'hint': f'Put an API key in {KEY_VARIABLES["openrouter"]}: https://openrouter.ai/settings/keys'}
    try:
        r = requests.get(f'{OPENROUTER}/key', headers={'Authorization': f'Bearer {key}'}, timeout=TIMEOUT, allow_redirects=False)
        if r.status_code in (401, 403):
            return {'ready': False, 'problem': 'bad_key', 'hint': 'OpenRouter refuses this API key'}
        r.raise_for_status()
        left = r.json()['data'].get('limit_remaining')
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as e:
        return {'ready': False, 'problem': 'unreachable', 'hint': f'Cannot reach openrouter.ai ({type(e).__name__})'}
    if left is not None and left <= 0:
        return {'ready': False, 'credit_usd': left, 'problem': 'no_credit', 'hint': 'The spending limit of this API key is used up'}
    return {'ready': True, 'credit_usd': left}  # None: the key has no limit of its own


def _ollama() -> dict[str, Any]:
    try:
        r = requests.get('http://localhost:11434/v1/models', timeout=5)
        r.raise_for_status()
        models = r.json()['data']
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return {'ready': False, 'problem': 'install', 'hint': f'Install it and start it: {INSTALL["ollama"]}'}
    if not models:
        return {'ready': False, 'problem': 'no_model', 'hint': 'Download a model that can read images: https://ollama.com/search?c=vision'}
    return {'ready': True}


def check(service: str, key: str | None = None) -> dict[str, Any]:
    """`key` replaces the one in the environment."""
    if service not in SERVICE_NAMES:
        raise InputError('unknown_service', f'unknown service {service!r}: choose one of {", ".join(SERVICE_NAMES)}')
    if service == 'openrouter':
        found = keys.find(service)
        state = _openrouter(key or (found[0] if found else None))
    else:
        state = _ollama() if service == 'ollama' else _tool(service)
    return {'service': service, **state}
