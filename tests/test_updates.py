"""Update check against the GitHub releases API (offline)."""

from __future__ import annotations

import queue

import pytest
import requests
import responses
from typer.testing import CliRunner

from antenati import cli as antenati_cli
from antenati import updates


def _reply(**kwargs) -> None:
    responses.add(responses.GET, updates.LATEST_RELEASE_API, **kwargs)


@pytest.mark.parametrize(
    ('installed', 'tag', 'newer'),
    [
        ('7.2', 'v7.3', True),
        ('7.9', 'v7.10', True),
        ('7.2', 'v7.2.1', True),
        ('7.2', 'v7.2', False),
        ('7.2', 'v7.2.0', False),
        ('8.0', 'v7.9', False),
        ('7.3.dev4+gabc1234', 'v7.4', False),
        ('0.0.0+local', 'v7.4', False),
    ],
)
@responses.activate
def test_newer_release(installed: str, tag: str, newer: bool) -> None:
    _reply(json={'tag_name': tag, 'html_url': 'https://example.com/ignored'})
    release = updates.fetch_latest_release(installed)
    assert release.newer is newer
    assert release.url == f'https://github.com/gcerretani/antenati/releases/tag/{tag}'


@responses.activate
def test_request_does_not_leak_portal_headers_or_version() -> None:
    _reply(json={'tag_name': 'v7.3'})
    updates.fetch_latest_release('7.2')
    headers = responses.calls[0].request.headers
    assert 'Referer' not in headers
    assert headers['User-Agent'] == 'antenati'


@pytest.mark.parametrize(
    'reply',
    [
        {'status': 403, 'json': {'message': 'API rate limit exceeded'}},
        {'status': 404, 'json': {}},
        {'body': 'not json'},
        {'json': []},
        {'json': {}},
        {'json': {'tag_name': 'nightly'}},
        {'json': {'tag_name': 'v7.3/../../evil'}},
        {'body': requests.ConnectionError('offline')},
    ],
)
@responses.activate
def test_failures_are_reported_as_one_error(reply: dict) -> None:
    _reply(**reply)
    with pytest.raises(updates.UpdateCheckError):
        updates.fetch_latest_release('7.2')


def test_startup_check_can_be_disabled_and_skips_development_builds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(updates.DISABLE_ENV, raising=False)
    assert updates.automatic_check_enabled('7.2')
    assert not updates.automatic_check_enabled('7.3.dev4+gabc1234')
    monkeypatch.setenv(updates.DISABLE_ENV, '1')
    assert not updates.automatic_check_enabled('7.2')


def _run(fetch) -> updates.LatestRelease | None:
    checker = updates.UpdateChecker(fetch)
    checker.start()
    checker.join(timeout=2.0)
    return checker.events.get_nowait()


def test_background_checker_publishes_release_or_none() -> None:
    release = updates.LatestRelease('7.3', True)
    assert _run(lambda: release) is release

    def offline() -> updates.LatestRelease:
        raise updates.UpdateCheckError('offline')

    def broken() -> updates.LatestRelease:
        raise RuntimeError('unexpected')

    assert _run(offline) is None
    assert _run(broken) is None


class _ReadyChecker:
    """Checker whose answer is already available when the command starts."""

    started = 0

    def __init__(self) -> None:
        self.events: queue.Queue[updates.LatestRelease | None] = queue.Queue()

    def start(self) -> None:
        type(self).started += 1
        self.events.put(updates.LatestRelease('99.0', True))


class _OfflineDownloader:
    def __init__(self, *_args, **_kwargs) -> None:
        pass

    def load(self) -> None:
        raise PermissionError('portal unavailable')


@pytest.mark.parametrize(
    ('interactive', 'enabled', 'extra', 'shown'),
    [
        (True, True, [], True),
        (False, True, [], False),
        (True, False, [], False),
        (True, True, ['--format', 'json'], False),
    ],
)
def test_cli_notice(monkeypatch: pytest.MonkeyPatch, interactive: bool, enabled: bool, extra: list[str], shown: bool) -> None:
    monkeypatch.setattr(_ReadyChecker, 'started', 0)
    monkeypatch.setattr(antenati_cli, 'UpdateChecker', _ReadyChecker)
    monkeypatch.setattr(antenati_cli, 'Downloader', _OfflineDownloader)
    monkeypatch.setattr(antenati_cli, '_is_interactive_terminal', lambda: interactive)
    monkeypatch.setattr(antenati_cli, 'automatic_check_enabled', lambda: enabled)

    result = CliRunner().invoke(antenati_cli.app, ['https://antenati.cultura.gov.it/ark:/12657/an_ua1/test', *extra])

    assert result.exit_code == 1
    assert 'portal unavailable' in result.output
    assert _ReadyChecker.started == int(shown)
    assert result.output.count('99.0 is available') == int(shown)


def test_cli_notice_does_not_wait_for_a_slow_answer(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    class _SilentChecker(_ReadyChecker):
        def start(self) -> None:
            pass

    monkeypatch.setattr(antenati_cli, 'UpdateChecker', _SilentChecker)
    antenati_cli._UpdateNotice().show()
    assert capsys.readouterr().err == ''
