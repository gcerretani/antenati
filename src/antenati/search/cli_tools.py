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
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PREFIXES = ('claude-cli/', 'codex-cli/')
TALK_TIMEOUT = 30  # seconds
WORKSPACE = 'antenati-cli-'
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


class QuotaReached(CliError):
    def __init__(self, message: str, resume_at: float):
        super().__init__(message)
        self.resume_at = resume_at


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


@contextmanager
def workspace() -> Iterator[str]:
    """An empty folder for a tool, so that it reads nothing of the user's. Children of Codex may keep it for some seconds: what is left goes away the next time."""
    for old in Path(tempfile.gettempdir()).glob(f'{WORKSPACE}*'):
        with suppress(OSError):
            if time.time() - old.stat().st_mtime > 600:
                old.rmdir()  # only if it is empty
    with tempfile.TemporaryDirectory(prefix=WORKSPACE, ignore_cleanup_errors=True) as folder:
        yield folder


def run(cmd: list[str], stdin: str, cwd: str, timeout: int) -> subprocess.CompletedProcess:
    """Run a tool to its end. It writes in files and not in pipes: Codex leaves children that keep a pipe open for many seconds after its answer."""
    exe = find(cmd[0])
    with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        given.write(stdin.encode())
        given.seek(0)
        with subprocess.Popen([exe, *cmd[1:]], stdin=given, stdout=out, stderr=err, env=child_env(cmd[0]), cwd=cwd, creationflags=NO_WINDOW) as process:
            try:
                process.wait(timeout)
            except subprocess.TimeoutExpired as e:
                process.kill()
                raise CliError(f'{cmd[0]}: no answer in {timeout} s') from e
            except BaseException:  # such as Ctrl+C
                process.kill()
                raise
        texts = []
        for file in (out, err):
            file.seek(0)
            texts.append(file.read().decode(errors='replace').replace('\r\n', '\n'))
    return subprocess.CompletedProcess(cmd, process.returncode, *texts)


def _end(process: subprocess.Popen[str]) -> None:
    """Close a tool that has answered. Its own children may keep the pipes open for long, so nobody waits for them to be empty."""
    with suppress(OSError):
        if process.stdin:
            process.stdin.close()  # it is how these tools are told to leave
    try:
        process.wait(1)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    if process.stdout:
        process.stdout.close()


def talk(tool: str, arguments: list[str], messages: list[dict[str, Any]], wanted: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
    """Send JSON lines to a command-line tool and return the first line that satisfies `wanted`."""
    executable = find(tool)
    with workspace() as folder:
        process = subprocess.Popen(
            [executable, *arguments],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding='utf-8',
            errors='replace',
            cwd=folder,
            env=child_env(tool),
            creationflags=NO_WINDOW,
        )
        timer = threading.Timer(TALK_TIMEOUT, process.kill)
        timer.start()
        try:
            assert process.stdin is not None and process.stdout is not None
            process.stdin.write(''.join(json.dumps(m) + '\n' for m in messages))
            process.stdin.flush()
            for line in process.stdout:
                try:
                    answer = json.loads(line)
                except ValueError:
                    continue
                if isinstance(answer, dict) and wanted(answer):
                    return answer
        except OSError as e:
            raise CliError(f'{tool}: {e}') from e
        finally:
            timer.cancel()
            _end(process)
    raise CliError(f'{tool} did not answer: update it and sign in')


def _quota_file(tool: str) -> Path:
    return Path(tempfile.gettempdir()) / f'antenati-{tool}-quota.json'


def _store_quota(tool: str, windows: dict[str, Any]) -> None:
    """The file is shared by all processes, so parallel runs stop together."""
    try:
        tmp = _quota_file(tool).with_suffix(f'.{os.getpid()}-{threading.get_ident()}')
        tmp.write_text(json.dumps(windows), encoding='utf-8')
        tmp.replace(_quota_file(tool))
    except OSError as e:
        logger.debug('Cannot save the quota of %s: %s', tool, e)


def save_quota(stdout: str) -> None:
    """Remember how full the subscription windows are, as Claude Code reports with every answer."""
    for line in stdout.splitlines():
        if '"rate_limit_info"' not in line:
            continue
        try:
            info = json.loads(line)['rate_limit_info']
            windows = dict(info.get('unifiedWindows') or {})
            if info.get('isUsingOverage') or info.get('status') == 'rejected':
                windows['overage'] = {'utilization': 1.0, 'resetsAt': info['resetsAt']}
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
        _store_quota('claude', windows)


CODEX_HANDSHAKE: list[dict[str, Any]] = [
    {'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'antenati', 'version': '0'}}},
    {'method': 'initialized'},
]
CODEX_REFRESH = 120  # seconds after which the quota is asked again, while pages go on
CODEX_STALE = 900  # seconds after which it is too old to start from
_codex_lock = threading.Lock()
_told: dict[str, str] = {}  # the pause already announced for each tool
_told_lock = threading.Lock()


def read_codex_quota() -> None:
    """Codex does not report its quota with the answers: it must be asked, which takes several seconds but uses no quota."""
    windows = {}
    try:
        answer = talk('codex', ['app-server'], [*CODEX_HANDSHAKE, {'id': 2, 'method': 'account/rateLimits/read'}], lambda d: d.get('id') == 2)
        limits = answer['result']['rateLimits']
        for name in ('primary', 'secondary'):
            if (w := limits.get(name)) and w.get('resetsAt'):
                windows[name] = {'utilization': w['usedPercent'] / 100, 'resetsAt': w['resetsAt']}
    except (CliError, KeyError, TypeError, AttributeError) as e:
        logger.warning('Codex does not say how much quota is left, so the search will not pause before using it up (%s)', e)
    _store_quota('codex', windows)  # even if empty, so as not to ask at every page


def _refresh_codex_quota() -> None:
    def age() -> float:
        try:
            return time.time() - _quota_file('codex').stat().st_mtime
        except OSError:
            return float('inf')

    if age() > CODEX_STALE:
        with _codex_lock:  # the first pages wait for the answer
            if age() > CODEX_STALE:
                read_codex_quota()
    elif age() > CODEX_REFRESH and _codex_lock.acquire(blocking=False):

        def refresh() -> None:
            try:
                read_codex_quota()
            finally:
                _codex_lock.release()

        threading.Thread(target=refresh, daemon=True, name='antenati-codex-quota').start()


def quota_limit() -> float:
    """How full a subscription window may get before the search pauses: ANTENATI_QUOTA_MAX, from 0 to 1."""
    try:
        return float(os.environ.get('ANTENATI_QUOTA_MAX') or 0.85)
    except ValueError:
        return 0.85


def quota_windows(tool: str) -> list[dict[str, Any]]:
    """How full each window was when the tool last said it."""
    try:
        windows = json.loads(_quota_file(tool).read_text(encoding='utf-8'))
        return [{'utilization': float(w.get('utilization') or 0), 'resetsAt': float(w['resetsAt'])} for w in windows.values()]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def quota_wait(tool: str, now: float | None = None) -> float:
    """Seconds to wait so as not to exceed the included quota and fall onto paid credits."""
    now = time.time() if now is None else now
    return max([0.0, *(w['resetsAt'] + 60 - now for w in quota_windows(tool) if w['utilization'] >= quota_limit())])


def wait_for_quota(tool: str, cancel: threading.Event | None = None, wait: bool = True) -> None:
    if billing_variable(tool, dict(os.environ)):
        return  # charged to an API account: there is no quota
    if tool == 'codex':
        _refresh_codex_quota()
    while (s := quota_wait(tool)) > 0:
        if not wait:
            raise QuotaReached(f'{tool.capitalize()} subscription almost used up', time.time() + s)
        until = time.strftime('%d/%m %H:%M', time.localtime(round((time.time() + s) / 60) * 60))
        with _told_lock:  # pages wait together: one of them says it for all
            if _told.get(tool) != until:
                _told[tool] = until
                logger.warning('%s subscription almost used up: waiting until %s. Press Ctrl+C to stop', tool.capitalize(), until)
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
    wait: bool = True,
) -> dict:
    """Run the tool and return an answer in the OpenAI chat format."""
    kind, name = model.split('/', 1)
    images = _images(image_urls)
    with workspace() as d:
        if kind == 'claude-cli':
            content: list[dict] = [{'type': 'text', 'text': text + _PLAIN}]
            content += [{'type': 'image', 'source': {'type': 'base64', 'media_type': mt, 'data': data}} for mt, data in images]
            cmd = ['claude', *CLAUDE_ARGUMENTS, '--model', name, '--system-prompt', system]
            if schema:
                cmd += ['--json-schema', json.dumps(schema)]
            if reasoning:
                cmd += ['--effort', 'low' if reasoning == 'minimal' else reasoning]
            msg = {'type': 'user', 'message': {'role': 'user', 'content': content}}
            wait_for_quota('claude', cancel, wait)
            r = run(cmd, json.dumps(msg) + '\n', d, timeout)
            save_quota(r.stdout)
            try:
                out, actual, usage = parse_claude(r.stdout)
            except CliError as e:
                raise CliError(f'{e} {r.stderr[-200:]}'.strip()) from e
        else:
            wait_for_quota('codex', cancel, wait)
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
            r = run([*cmd, '-'], f"{system}\n\n{text}{_PLAIN}\nNon usare strumenti né comandi: guarda solo l'immagine.", d, timeout)
            try:
                out, usage = parse_codex(r.stdout)
            except CliError as e:
                raise CliError(f'{e} {r.stderr[-200:]}'.strip()) from e
            actual = name
            usage['cost'] = None if billing_variable('codex', dict(os.environ)) else 0.0
    return {'model': actual, 'provider': kind, 'usage': usage, 'choices': [{'message': {'content': out}, 'finish_reason': 'stop'}]}
