"""Claude Code and Codex as readers, the SERVICE[:MODEL] notation and the lists of models."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest
import responses

from antenati.search import cli_tools, parse_reader
from antenati.search.catalogue import list_models
from antenati.search.recipes import RECIPES


def test_tools_keep_their_own_sign_in_but_not_other_keys() -> None:
    env = {
        'ANTHROPIC_API_KEY': 'a', 'CLAUDE_CODE_OAUTH_TOKEN': 'b', 'CLAUDE_CONFIG_DIR': 'c', 'CLAUDE_CODE_USE_BEDROCK': '1', 'CLAUDECODE': '1',
        'CLAUDE_CODE_SESSION_ID': 'x', 'OPENAI_API_KEY': 'd', 'CODEX_API_KEY': 'e', 'OPENROUTER_API_KEY': 'f', 'PATH': 'p',
    }  # fmt: skip
    claude = {'ANTHROPIC_API_KEY', 'CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_USE_BEDROCK', 'PATH'}
    assert set(cli_tools.child_env('claude', env)) == claude
    assert set(cli_tools.child_env('codex', env)) == {'OPENAI_API_KEY', 'CODEX_API_KEY', 'PATH'}
    assert cli_tools.billing_variable('claude', env) == 'ANTHROPIC_API_KEY'
    assert cli_tools.billing_variable('claude', {'CLAUDE_CODE_OAUTH_TOKEN': 'b'}) is None


def test_parse_claude() -> None:
    init = {'type': 'system', 'subtype': 'init', 'model': 'm', 'apiKeySource': 'none'}
    result = {
        'type': 'result', 'subtype': 'success', 'is_error': False, 'structured_output': {'lines': []}, 'total_cost_usd': 0.02,
        'usage': {'input_tokens': 2, 'cache_creation_input_tokens': 8, 'output_tokens': 5},
    }  # fmt: skip
    text, model, usage = cli_tools.parse_claude('\n'.join(map(json.dumps, (init, result))))
    assert (json.loads(text), model, usage['prompt_tokens'], usage['cost']) == ({'lines': []}, 'm', 10, 0.0)
    paid = cli_tools.parse_claude('\n'.join(map(json.dumps, ({**init, 'apiKeySource': 'ANTHROPIC_API_KEY'}, result))))
    assert paid[2]['cost'] == 0.02  # so the spending limit works
    with pytest.raises(cli_tools.CliError, match='limit'):
        cli_tools.parse_claude(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'limit'}))


def test_parse_codex() -> None:
    events = [
        {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': '{"lines":[]}'}},
        {'type': 'turn.completed', 'usage': {'input_tokens': 3, 'output_tokens': 1}},
    ]
    assert cli_tools.parse_codex('\n'.join(map(json.dumps, events)))[0] == '{"lines":[]}'
    with pytest.raises(cli_tools.CliError):
        cli_tools.parse_codex(json.dumps({'type': 'turn.failed', 'error': 'limit'}))


@pytest.fixture
def quota(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(cli_tools, '_quota_file', lambda tool: tmp_path / f'{tool}.json')
    for variable in ('ANTENATI_QUOTA_MAX', 'CODEX_API_KEY'):
        monkeypatch.delenv(variable, raising=False)
    return tmp_path / 'codex.json'


def test_claude_quota(quota: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert cli_tools.quota_wait('claude', 1000) == 0
    window = {'fiveHour': {'utilization': 0.9, 'resetsAt': 1500}}
    cli_tools.save_quota(json.dumps({'rate_limit_info': {'unifiedWindows': window}}))
    assert cli_tools.quota_wait('claude', 1000) == 560 and cli_tools.quota_wait('codex', 1000) == 0
    monkeypatch.setenv('ANTENATI_QUOTA_MAX', '0.95')
    assert cli_tools.quota_wait('claude', 1000) == 0


def test_codex_quota(quota: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    used, asked = [84, 12], []
    answer = threading.Event()
    answer.set()

    def talk(*_args: object) -> dict:
        asked.append(1)
        answer.wait(5)
        windows = [{'usedPercent': u, 'resetsAt': time.time() + 1000} for u in used]
        return {'result': {'rateLimits': {'primary': windows[0], 'secondary': windows[1]}}}

    monkeypatch.setattr(cli_tools, 'talk', talk)
    cli_tools.wait_for_quota('codex')
    cli_tools.wait_for_quota('codex')
    assert len(asked) == 1  # not at every page

    # A little later it is asked again in the background, and the page does not wait for it.
    used[1] = 85
    os.utime(quota, (time.time() - 200,) * 2)
    answer.clear()  # Codex answers only after the page has gone on: otherwise the page would rightly wait for the new quota
    cli_tools.wait_for_quota('codex')
    answer.set()
    for thread in threading.enumerate():
        if thread.name == 'antenati-codex-quota':
            thread.join(5)
    assert len(asked) == 2 and 1000 < cli_tools.quota_wait('codex') < 1100
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(cli_tools.CliError, match='cancelled'):
        cli_tools.wait_for_quota('codex', cancel)
    monkeypatch.setenv('CODEX_API_KEY', 'k')
    cli_tools.wait_for_quota('codex')  # charged elsewhere: no pause


def test_unknown_codex_quota_does_not_block(quota: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr(cli_tools, 'talk', lambda *_args: {'error': {'message': 'not signed in with ChatGPT'}})
    cli_tools.wait_for_quota('codex')
    cli_tools.wait_for_quota('codex')
    assert len(caplog.records) == 1 and 'quota' in caplog.text


def test_reader_notation() -> None:
    assert parse_reader('openrouter').recipe is RECIPES['openrouter']
    assert parse_reader(' Claude ').recipe is parse_reader('claude:sonnet').recipe is RECIPES['claude']
    opus = parse_reader('claude:opus')
    assert opus.recipe.models == ['claude-cli/opus'] and not opus.recipe.measured and opus.uses_account
    local = parse_reader('ollama:qwen3-vl:8b')
    assert local.recipe.models == ['qwen3-vl:8b'] and local.local and local.recipient is None and local.key_variable is None
    for bad in ('', 'gemini', 'ollama', 'claude:', 'claude:--help'):
        with pytest.raises(ValueError):
            parse_reader(bad)


@responses.activate
def test_openrouter_models() -> None:
    def model(name: str, *kinds: str) -> dict:
        return {'id': name, 'name': name.upper(), 'architecture': {'input_modalities': list(kinds)}}

    reader = RECIPES['openrouter'].search
    models = [model('z', 'text', 'image'), model(reader, 'image'), model('blind', 'text'), model('z:batch', 'image')]
    responses.get('https://openrouter.ai/api/v1/models', json={'data': models})
    assert [(m.name, m.default) for m in list_models('openrouter')] == [(reader, True), ('z', False)]
    responses.replace(responses.GET, 'https://openrouter.ai/api/v1/models', status=500)
    with pytest.raises(ValueError, match='openrouter'):
        list_models('openrouter')


def test_talk_reads_the_wanted_answer_and_stops_the_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_tools, 'find', lambda _tool: sys.executable)
    code = 'import sys,time; print("noise"); print(\'{"id": 1}\'); print(sys.stdin.readline(), flush=True); time.sleep(60)'
    assert cli_tools.talk('codex', ['-c', code], [{'id': 2, 'x': 'è'}], lambda d: d.get('id') == 2) == {'id': 2, 'x': 'è'}
    with pytest.raises(cli_tools.CliError):
        cli_tools.talk('codex', ['-c', 'pass'], [], lambda _d: True)


def test_missing_tool_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_tools.shutil, 'which', lambda _tool: None)
    with pytest.raises(ValueError, match='codex not found'):
        list_models('codex')
