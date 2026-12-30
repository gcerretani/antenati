"""The ``antenati search`` command, from the arguments to the files it writes."""

from __future__ import annotations

import ast
import csv
import json
import signal
import sys
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from antenati import cli, i18n, register_search_cli, search_cli, search_ui
from antenati.search import CONFIRMED, Finding, Page, PageResult, Report, load_pages, parse_reader, select_pages
from antenati.search.engines import Answer, ChatService, EngineError, Question
from antenati.search.export import report_payload
from antenati.search.reading import by_act, match, parse_line

runner = CliRunner()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / 'register'
    path.mkdir()
    for number in range(1, 5):
        Image.new('RGB', (60, 40), (number * 10, 0, 0)).save(path / f'pag-{number}.png')
    return path


class Service:
    """Page 1: confirmed; 2: similar; 3: to check; 4: nothing."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, int]] = []
        self.broken: set[int] = set()
        self.cost = 0.01
        self.on_ask = lambda: None

    def ask(self, q: Question, _cancel: object) -> Answer:
        import io

        page = round(Image.open(io.BytesIO(q.images[0])).convert('RGB').getpixel((5, 5))[0] / 10)  # type: ignore[index]
        self.asked.append((q.name, page))
        self.on_ask()
        if page in self.broken:
            raise EngineError('HTTP 503')
        if q.name == 'search_compact':
            return Answer({'found': [] if page == 4 else [{'query': 'Ferretti', 'status': 'present', 'written_as': 'Ferretti'}]}, self.cost)
        name = {1: 'Feretti, =Anna', 2: 'Ferrelti, Pia', 3: 'Neri, Ugo'}[page]
        return Answer({'lines': [f'7 | 3 maggio | nascita | nato: {name}; padre: Verdi, Luigi']}, self.cost)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Service:
    fake = Service()
    monkeypatch.setattr(ChatService, 'ask', lambda _self, q, cancel: fake.ask(q, cancel))
    for module in (search_cli, register_search_cli):
        monkeypatch.setattr(module, 'user_data_dir', lambda: tmp_path / 'data')
    monkeypatch.setattr(search_cli, '_is_interactive_terminal', lambda: False)
    monkeypatch.setattr(search_ui.console, '_width', 200)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'secret')
    return fake


def run(*args: object, **kwargs):
    return runner.invoke(search_cli.app, ['search', *map(str, args)], **kwargs)


def test_results_and_free_rerun(folder: Path, service: Service, tmp_path: Path) -> None:
    result = run(folder, 'Ferretti', 'Bruni', '--yes')
    assert result.exit_code == 0, result.output
    out = result.output
    assert out.index('Confirmed (1)') < out.index('Similar readings, perhaps another surname (1)') < out.index('To check by eye (1)')
    assert '=Anna Feretti (nato) · nascita, 3 maggio, no. 7' in out and 'with Luigi Verdi (padre)' in out
    assert 'Pages read: 4. Never seen: Bruni' in out and 'openrouter.ai' in out and 'ko-fi' not in out
    asked = len(service.asked)
    saved = tmp_path / 'r.csv'
    again = run(folder, 'Ferretti', 'Bruni', '--yes', '-o', saved)
    assert again.exit_code == 0 and len(service.asked) == asked and 'Spent: 0.00 USD' in again.output
    with saved.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert [(r['status'], r['page'], r['file']) for r in rows] == [
        ('confirmed', '1', 'pag-1.png'),
        ('similar', '2', 'pag-2.png'),
        ('to_check', '3', 'pag-3.png'),
    ]
    assert rows[0]['person'] == "'=Anna Feretti"  # not a formula
    assert not any('secret' in p.read_text(encoding='utf-8') for p in (tmp_path / 'data').rglob('*.json'))


def test_json_is_clean_and_reports_unread_pages(folder: Path, service: Service, tmp_path: Path) -> None:
    service.broken = {4}
    result = run(folder, 'Ferretti', '--yes', '--format', 'json', '-o', tmp_path / 'r.json')
    payload = json.loads(result.stdout)
    assert result.exit_code == 1 and json.loads((tmp_path / 'r.json').read_text(encoding='utf-8')) == payload
    assert payload['operation'] == 'search' and payload['schema_version'] == 1 and not payload['result']['complete']
    assert [f['status'] for f in payload['result']['findings']] == ['confirmed', 'similar', 'to_check']
    assert [(p['page'], p['error']) for p in payload['result']['unread']] == [(4, 'HTTP 503')]
    run(folder, 'Ferretti', '--yes', '-o', tmp_path / 'r.csv')
    assert 'not_read,,,4,pag-4.png' in (tmp_path / 'r.csv').read_text(encoding='utf-8-sig')


def test_credit_comes_only_with_a_useful_result(folder: Path, service: Service) -> None:
    found = json.loads(run(folder, 'Ferretti', '--yes', '--format', 'json').stdout)
    assert found['credit']['tool'].startswith('antenati ') and found['credit']['support'] == 'https://ko-fi.com/gcerretani'
    for args in (['--pages', '3-4', '--yes'], ['--dry-run']):  # flagged only at first glance; nothing sent
        assert 'credit' not in json.loads(run(folder, 'Ferretti', *args, '--format', 'json').stdout)


def test_failed_rereading_is_not_a_complete_search(folder: Path, service: Service) -> None:
    ask = service.ask
    failing = lambda q, c: ask(q, c) if q.name == 'search_compact' else (_ for _ in ()).throw(EngineError('HTTP 503'))  # noqa: E731
    service.ask = failing  # type: ignore[method-assign]
    result = run(folder, 'Ferretti', '--yes', '--pages', '1')
    assert result.exit_code == 1 and 'not read again' in result.output and 'Run the same command again' in result.output


def test_dry_run_sends_nothing(folder: Path, service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('OPENROUTER_API_KEY')
    text = run(folder, 'Ferretti', '--dry-run', '--pages', '2,4')
    assert text.exit_code == 0 and 'openrouter.ai' in text.output and 'to read again' in text.output
    payload = json.loads(run(folder, 'Ferretti', '--dry-run', '--pages', '2,4', '--format', 'json').stdout)
    assert payload['plan']['pages'] == '2,4' and payload['plan']['recipient'] == 'openrouter.ai'
    assert not service.asked


def test_nothing_is_sent_without_consent_or_key(folder: Path, service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    assert '--yes' in run(folder, 'Ferretti').output
    monkeypatch.setattr(search_cli, '_is_interactive_terminal', lambda: True)
    assert run(folder, 'Ferretti', input='n\n').exit_code == 1
    monkeypatch.delenv('OPENROUTER_API_KEY')
    assert 'OPENROUTER_API_KEY' in run(folder, 'Ferretti', '--yes', '--format', 'json').output
    assert 'MY_KEY' in run(folder, 'Ferretti', '--yes', '--key-env', 'MY_KEY').output
    assert not service.asked
    result = run(folder, 'Ferretti', input='y\ntyped-key\n')
    assert result.exit_code == 0 and service.asked and 'typed-key' not in result.output and 'ko-fi' in result.output


def test_support_line_needs_a_result(folder: Path, service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search_cli, '_is_interactive_terminal', lambda: True)
    assert 'ko-fi' not in run(folder, 'Ferretti', '--pages', '3-4', input='y\n').output


def test_spending_limit(folder: Path, service: Service) -> None:
    result = run(folder, 'Ferretti', '--yes', '--max-cost', '0.02', '-n', '1')
    assert result.exit_code == 1 and '--max-cost' in result.output and 'NOT read' in result.output and len(service.asked) == 2


def test_ctrl_c_keeps_what_was_read(folder: Path, service: Service) -> None:
    previous = signal.getsignal(signal.SIGINT)
    service.on_ask = lambda: signal.raise_signal(signal.SIGINT) if len(service.asked) == 4 else None
    result = run(folder, 'Ferretti', '--yes', '-n', '1')
    assert result.exit_code == 130 and 'Confirmed (1)' in result.output and 'NOT read' in result.output
    assert signal.getsignal(signal.SIGINT) is previous


@pytest.mark.parametrize(
    ('args', 'message'),
    [
        (['Re'], 'three letters'),
        (['Rossi', '--with', 'gemini'], 'unknown service'),
        (['Rossi', '--with', 'ollama'], 'antenati models ollama'),
        (['Rossi', '--pages', '9'], 'pages 1-4'),
        (['Rossi', '-o', 'r.txt'], '.json'),
    ],
)
def test_wrong_arguments(folder: Path, service: Service, args: list[str], message: str) -> None:
    result = run(folder, *args, '--yes', env={'COLUMNS': '300'})
    assert result.exit_code in (1, 2) and message in ' '.join(result.output.split())
    assert not service.asked


def test_select_pages(folder: Path) -> None:
    pages = load_pages(folder)
    assert [p.number for p in select_pages(pages, ' 4, 1-2,2')] == [1, 2, 4]
    for bad in ('', '0', '1-9', 'a', '1,,2', '-3'):
        with pytest.raises(ValueError):
            select_pages(pages, bad)


def test_api_account_is_announced(folder: Path, service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    monkeypatch.delenv('ANTHROPIC_AUTH_TOKEN', raising=False)
    assert 'quota of your subscription' in run(folder, 'Ferretti', '--dry-run', '--with', 'claude').output
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'k')
    assert 'because ANTHROPIC_API_KEY is set' in run(folder, 'Ferretti', '--dry-run', '--with', 'claude').output


def test_model_text_cannot_control_the_terminal() -> None:
    text = search_ui.act_text({'people': [{'name': 'Anna\x1b[2J', 'role': '[red]nato'}], 'event': 'nascita\x1b[2J'}).plain
    assert '\x1b' not in text and '[red]nato' in text


def test_an_act_is_shown_once(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    lines = [
        '5 | 6 maggio 1847 | matrimonio | sposa: Rossi, Anna; sposo: Neri, Luigi; padre: Rossi, Ugo',
        '6 | 6 maggio 1847 | matrimonio | sposa: Rossi, Anna; sposo: Bruni, Pio',
    ]
    records = match([parse_line(x) for x in lines], 'Rossi')
    assert [len(act['people']) for act in by_act(records)] == [2, 1]  # two brides with the same name are two acts
    page = PageResult(Page(Path('pag-1.jpg'), 1, '1'), [Finding('Rossi', 'Rossi', True, CONFIRMED, records)], complete=True)
    monkeypatch.setattr(search_ui.console, '_width', 200)
    payload = report_payload(tmp_path, parse_reader('claude'), Report(['Rossi'], [page]))
    search_ui.render_report(payload['result'], 1)
    out = capsys.readouterr().out
    assert 'Anna Rossi (sposa), Ugo Rossi (padre) · matrimonio, 6 maggio 1847, no. 5' in out
    assert out.count('no. 5') == 1 and out.count('Luigi Neri (sposo)') == 1 and out.count('Ugo Rossi') == 1


def test_main_dispatches_without_touching_downloads(monkeypatch: pytest.MonkeyPatch) -> None:
    called = []
    monkeypatch.setattr(search_cli, 'main', lambda: called.append('search'))
    monkeypatch.setattr(cli, 'app', lambda **_: called.append('download'))
    monkeypatch.setattr(search_cli, 'app', None)
    for argv in (['search', '-h'], ['register', 'list'], ['https://example.org/search'], []):
        monkeypatch.setattr(sys, 'argv', ['antenati', *argv])
        cli.main()
    assert called == ['search', 'search', 'download', 'download']


def test_every_message_is_translated() -> None:
    for source in Path(cli.__file__).parent.rglob('*.py'):
        for node in ast.walk(ast.parse(source.read_text(encoding='utf-8'))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == '_':
                assert isinstance(node.args[0], ast.Constant) and node.args[0].value in i18n.CATALOGS['it']


def test_quick_and_locate(folder: Path, service: Service) -> None:
    quick = run(folder, 'Ferretti', '--yes', '--quick', '--format', 'json')
    data = json.loads(quick.stdout)
    assert data['options']['quick'] and {f['status'] for f in data['result']['findings']} == {'to_check'}
    assert 'without --quick' in run(folder, 'Ferretti', '--yes', '--quick').output
    plans = [json.loads(run(folder, 'Ferretti', '--dry-run', '--format', 'json', *o).stdout)['plan'] for o in ((), ('--quick',), ('--locate',))]
    assert [p['usd_per_flagged_page'] for p in plans] == [0.010, 0.0, 0.012]
    assert plans[0]['already_read'] != plans[1]['already_read']
    both = run(folder, 'Ferretti', '--yes', '--quick', '--locate', '--format', 'json')
    assert both.exit_code == 2 and json.loads(both.stdout)['error']['code'] == 'bad_options'


def test_search_in_many_registers(folder: Path, service: Service, tmp_path: Path) -> None:
    from antenati import library

    def many(*args: str):
        return runner.invoke(search_cli.app, ['register', 'search', *args])

    for directory in (folder, tmp_path / 'gone'):
        directory.mkdir(exist_ok=True)
        library.remember(directory)
    (tmp_path / 'gone').rmdir()
    plan = json.loads(many('Ferretti', '--dry-run', '--format', 'json').stdout)['result']['plan']
    assert [r['pages'] for r in plan['registers']] and len(plan['folders_missing']) == 1 and not service.asked
    assert many('Ferretti', '--format', 'json').exit_code == 1  # no consent
    out = many('Ferretti', '--yes', '--format', 'json', '--progress')
    assert json.loads(out.stdout)['credit']['tool'].startswith('antenati ')
    result = json.loads(out.stdout)['result']
    assert [r['id'] for r in result['registers']] == [library.register_id(folder)] and result['cost_usd'] >= 0
    assert result['complete'] and len(result['registers'][0]['findings']) == 3
    asked = len(service.asked)
    again = json.loads(many('Ferretti', '--yes', '--format', 'json').stdout)['result']
    assert again['complete'] and again['registers'] == [] and len(service.asked) == asked  # nothing is read twice
    assert many('Ferretti', '--place', 'nowhere', '--yes').exit_code == 1


def test_many_registers_one_damaged_one_interrupted(folder: Path, service: Service, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from antenati import library

    def many(*args: str) -> tuple[int, dict]:
        out = runner.invoke(search_cli.app, ['register', 'search', 'Ferretti', '--never-searched', '--yes', '--format', 'json', *args])
        return out.exit_code, json.loads(out.stdout)

    (tmp_path / 'empty').mkdir()
    for directory in (folder, tmp_path / 'empty'):
        library.remember(directory)
    whole = [p.name for p in sorted(folder.glob('*.png'))]
    reader = search_cli.parse_reader('openrouter').name
    library.begin_search(folder, reader, ['Ferretti'], whole)
    library.save_search(folder, reader, ['Ferretti'], [], whole[:1])  # it was interrupted after the first page
    code, data = many('--dry-run')
    assert code == 0 and [r['error']['code'] for r in data['result']['plan']['unreadable']] == ['no_images'] and len(data['result']['plan']['registers']) == 1

    def broken(*_args: object, **_options: object) -> None:
        raise OSError('no network')

    one = many()  # the damaged one does not stop the other, but the search is not complete
    assert one[0] == 1 and not one[1]['result']['complete'] and len(one[1]['result']['registers']) == 1
    for name in ('one', 'two'):
        (tmp_path / name).mkdir()
        (tmp_path / name / 'pag-1.png').write_bytes((folder / whole[0]).read_bytes())
        library.remember(tmp_path / name)
    real, calls = register_search_cli.search, []

    def second_fails(*args: object, **options: object) -> object:
        calls.append(1)
        return broken() if len(calls) == 2 else real(*args, **options)

    monkeypatch.setattr(register_search_cli, 'search', second_fails)
    code, data = many()  # what was found before the error is told
    assert code == 1 and len(data['result']['registers']) == 1 and data['result']['error']['message'] == 'no network'
