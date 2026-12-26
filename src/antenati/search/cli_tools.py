# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Models used through the official command-line tools the user is already signed in to.

- `claude-cli/sonnet` (or haiku, opus, or a full id): Claude Code, `claude -p`;
- `codex-cli/default` (or a model id): Codex, `codex exec`.

The tools are run unmodified and sign in as the user configured them: antenati never reads their credentials, nor disables
any way to sign in. If the user set an API key for the tool, usage is charged there: see `billing_variable`.
The tools run in an empty folder and without customisations, so the model sees no project file and reading stays blind.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

PREFIXES = ('claude-cli/', 'codex-cli/')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
CLAUDE_ARGUMENTS = [
    '-p',
    '--safe-mode',
    '--tools',
    '',
    '--no-session-persistence',
    '--input-format',
    'stream-json',
    '--output-format',
    'stream-json',
    '--verbose',
]
# Keys of the other services: not the business of the tool being run.
_FOREIGN = {'claude': ('OPENAI', 'CODEX', 'OPENROUTER'), 'codex': ('ANTHROPIC', 'CLAUDE', 'OPENROUTER')}
# Set by Claude Code for the commands it runs: they describe that session, not how to sign in.
_SESSION = (
    'CLAUDECODE',
    'CLAUDE_PID',
    'CLAUDE_EFFORT',
    'CLAUDE_CODE_SESSION',
    'CLAUDE_CODE_CHILD',
    'CLAUDE_CODE_MESSAGING',
    'CLAUDE_CODE_STARTER',
    'CLAUDE_CODE_ENTRYPOINT',
    'CLAUDE_CODE_EXECPATH',
)
_BILLING = {
    'claude': ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY'),
    'codex': ('CODEX_API_KEY',),
}
_PLAIN = '\n\nMetti nel JSON solo i dati richiesti: niente commenti, note o markdown.'


class CliError(RuntimeError):
    pass


def is_cli_model(model: str) -> bool:
    return model.startswith(PREFIXES)


def child_env(tool: str, env: dict[str, str] | None = None) -> dict[str, str]:
    """The environment for `tool`: everything the user set for it, without other services' keys."""
    drop = _FOREIGN[tool] + _SESSION
    return {k: v for k, v in (dict(os.environ) if env is None else env).items() if not k.upper().startswith(drop)}


def billing_variable(tool: str, env: dict[str, str]) -> str | None:
    """The variable, if any, that makes the tool charge an account other than the subscription."""
    return next((v for v in _BILLING[tool] if env.get(v)), None)


def find(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise CliError(f'{tool} not found: install it and sign in first')
    return path


def _run(cmd: list[str], stdin: str, cwd: str, timeout: int) -> subprocess.CompletedProcess:
    exe = find(cmd[0])
    try:
        return subprocess.run(
            [exe, *cmd[1:]],
            input=stdin,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=child_env(cmd[0]),
            cwd=cwd,
            timeout=timeout,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired as e:
        raise CliError(f'{cmd[0]}: no answer in {timeout} s') from e


def _quota_file() -> Path:
    return Path(tempfile.gettempdir()) / 'antenati-claude-quota.json'


def save_quota(stdout: str) -> None:
    """Remember how full the subscription windows are, as Claude Code reports with every answer.
    The file is shared by all processes, so parallel runs stop together."""
    for line in stdout.splitlines():
        if '"rate_limit_info"' not in line:
            continue
        try:
            info = json.loads(line)['rate_limit_info']
            windows = dict(info.get('unifiedWindows') or {})
            if info.get('isUsingOverage') or info.get('status') == 'rejected':
                windows['overage'] = {'utilization': 1.0, 'resetsAt': info['resetsAt']}
            tmp = _quota_file().with_suffix(f'.{os.getpid()}')
            tmp.write_text(json.dumps(windows), encoding='utf-8')
            tmp.replace(_quota_file())
        except (json.JSONDecodeError, KeyError, TypeError, OSError):
            continue


def quota_wait(now: float | None = None) -> float:
    """Seconds to wait so as not to exceed the included quota and fall onto paid credits.
    The threshold is ANTENATI_CLAUDE_MAX (default 0.85)."""
    now = time.time() if now is None else now
    limit = float(os.environ.get('ANTENATI_CLAUDE_MAX') or 0.85)
    try:
        windows = json.loads(_quota_file().read_text(encoding='utf-8'))
        full = [float(w['resetsAt']) for w in windows.values() if float(w.get('utilization') or 0) >= limit]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 0.0
    return max([0.0, *(t + 60 - now for t in full)])


def wait_for_quota(cancel: threading.Event | None = None) -> None:
    told = False
    while (s := quota_wait()) > 0:
        if not told:
            logger.warning('Claude subscription almost used up: waiting until %s', time.strftime('%d/%m %H:%M', time.localtime(time.time() + s)))
            told = True
        if (cancel or threading.Event()).wait(min(s, 60)):
            raise CliError('cancelled')


def parse_claude(stdout: str) -> tuple[str, str, dict]:
    """(JSON text, actual model, usage with its cost) from the stream-json output of `claude -p`."""
    model, result, subscription = '', None, True
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get('type') == 'system' and e.get('subtype') == 'init':
            model = e.get('model') or ''
            subscription = e.get('apiKeySource') in (None, 'none')
        elif e.get('type') == 'result':
            result = e
    if result is None:
        raise CliError('claude: no result')
    if result.get('is_error') or result.get('subtype') != 'success':
        raise CliError(f'claude: {str(result.get("result") or result.get("subtype"))[:300]}')
    out = result.get('structured_output')
    text = json.dumps(out, ensure_ascii=False) if out is not None else str(result.get('result') or '')
    u = result.get('usage') or {}
    prompt = sum(int(u.get(k) or 0) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))
    return (
        text,
        model,
        {'prompt_tokens': prompt, 'completion_tokens': int(u.get('output_tokens') or 0), 'cost': 0.0 if subscription else result.get('total_cost_usd')},
    )


def parse_codex(stdout: str) -> tuple[str, dict]:
    text, usage, err = None, {}, ''
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = e.get('item') or {}
        if e.get('type') == 'item.completed' and item.get('type') == 'agent_message':
            text = item.get('text')
        elif e.get('type') == 'turn.completed':
            u = e.get('usage') or {}
            usage = {'prompt_tokens': int(u.get('input_tokens') or 0), 'completion_tokens': int(u.get('output_tokens') or 0)}
        elif e.get('type') in ('error', 'turn.failed'):
            err = json.dumps(e, ensure_ascii=False)[:300]
    if text is None or not usage:
        raise CliError(f'codex: {err or "no result"}')
    return text, usage


def _images(urls: list[str]) -> list[tuple[str, str]]:
    out = []
    for u in urls:
        head, data = u.split(',', 1)
        out.append((head[5:].split(';')[0], data))
    return out


def call(
    model: str,
    system: str,
    text: str,
    image_urls: list[str],
    schema: dict | None,
    reasoning: str | None = None,
    timeout: int = 300,
    cancel: threading.Event | None = None,
) -> dict:
    """Run the tool and return an answer in the OpenAI chat format."""
    kind, name = model.split('/', 1)
    images = _images(image_urls)
    with tempfile.TemporaryDirectory(prefix='antenati-cli-', ignore_cleanup_errors=True) as d:
        if kind == 'claude-cli':
            content: list[dict] = [{'type': 'text', 'text': text + _PLAIN}]
            content += [{'type': 'image', 'source': {'type': 'base64', 'media_type': mt, 'data': data}} for mt, data in images]
            cmd = ['claude', *CLAUDE_ARGUMENTS, '--model', name, '--system-prompt', system]
            if schema:
                cmd += ['--json-schema', json.dumps(schema)]
            if reasoning:
                cmd += ['--effort', 'low' if reasoning == 'minimal' else reasoning]
            msg = {'type': 'user', 'message': {'role': 'user', 'content': content}}
            if not billing_variable('claude', dict(os.environ)):
                wait_for_quota(cancel)
            r = _run(cmd, json.dumps(msg) + '\n', d, timeout)
            save_quota(r.stdout)
            try:
                out, actual, usage = parse_claude(r.stdout)
            except CliError as e:
                raise CliError(f'{e} {r.stderr[-200:]}'.strip()) from e
        else:
            cmd = ['codex', 'exec', '--ephemeral', '--ignore-user-config', '--skip-git-repo-check', '-s', 'read-only', '--json']
            if name != 'default':
                cmd += ['-m', name]
            if reasoning:
                cmd += ['-c', f'model_reasoning_effort="{"low" if reasoning == "minimal" else reasoning}"']
            if schema:
                sp = Path(d) / 'schema.json'
                sp.write_text(json.dumps(schema), encoding='utf-8')
                cmd += ['--output-schema', str(sp)]
            for i, (mt, data) in enumerate(images):
                ip = Path(d) / f'image{i}.{"png" if "png" in mt else "jpg"}'
                ip.write_bytes(base64.b64decode(data))
                cmd += ['-i', str(ip)]
            r = _run([*cmd, '-'], f"{system}\n\n{text}{_PLAIN}\nNon usare strumenti né comandi: guarda solo l'immagine.", d, timeout)
            try:
                out, usage = parse_codex(r.stdout)
            except CliError as e:
                raise CliError(f'{e} {r.stderr[-200:]}'.strip()) from e
            actual = name
            usage['cost'] = None if billing_variable('codex', dict(os.environ)) else 0.0
    return {'model': actual, 'provider': kind, 'usage': usage, 'choices': [{'message': {'content': out}, 'finish_reason': 'stop'}]}
