from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest


def _run(code: str, *args: str) -> subprocess.CompletedProcess[bytes]:
    """Run Python as on Windows with redirected output, where the streams use the system code page."""
    env = {**os.environ, 'PYTHONIOENCODING': 'cp1252', 'PYTHONUTF8': '0', 'ANTENATI_LANG': 'en'}
    return subprocess.run([sys.executable, '-c', code, *args], capture_output=True, env=env, check=False, timeout=60)


# `ć` is not in cp1252, `à` is there as a single byte.
@pytest.mark.parametrize('name', ['società', 'Petrović'])
def test_json_on_stdout_is_utf8_when_redirected(name: str) -> None:
    code = 'from antenati.cli import main; main()'
    result = _run(code, 'search', f'missing-{name}', 'Rossi', '--dry-run', '--format', 'json')

    assert result.returncode == 2, result.stderr
    assert name in result.stdout.decode('utf-8')
    assert json.loads(result.stdout)['error']['code'] == 'bad_arguments'


def test_json_events_on_stderr_are_utf8_when_redirected() -> None:
    code = """
from antenati import cli_json
from antenati.search_run import json_progress

def app(**_options):
    with json_progress(1, folder='società Petrović'):
        pass

cli_json.run_app(app, ['--format=json'])
"""
    result = _run(code)

    assert result.returncode == 0, result.stderr
    assert 'società Petrović' in result.stderr.decode('utf-8')
    assert json.loads(result.stderr)['folder'] == 'società Petrović'
