"""Registers, saved results and marks, and the commands an agent uses to handle them."""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import responses
from typer.testing import CliRunner

from antenati import cli, library, search_cli
from antenati.errors import InputError
from antenati.search import readiness
from antenati.search.cli_tools import QuotaReached, wait_for_quota

runner = CliRunner()


def finding(file: str, surname: str = 'Rossi', status: str = 'confirmed', page: int = 1) -> dict:
    people = [{'name': f'Anna {surname}', 'role': 'sposa'}, {'name': f'Ugo {surname}', 'role': 'padre'}]
    act = {'event': 'matrimonio', 'date': None, 'number': '5', 'people': people, 'others': ['Pio Neri (sposo)']}
    return {
        'id': library.finding_id(file, surname), 'status': status, 'surname': surname, 'page': page, 'path': str(Path('x') / file), 'label': '', 'url': None,
        'written_as': surname, 'reread': True, 'maybe_blank': False, 'acts': [act] if status != 'to_check' else [], 'near': [],
    }  # fmt: skip


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / 'register'
    path.mkdir()
    for number in range(1, 4):
        (path / f'pag-{number}.jpg').touch()
    return path


def run(*args: object):
    return runner.invoke(search_cli.app, [*map(str, args)])


def test_searches_add_up(folder: Path) -> None:
    files = ['pag-1.jpg', 'pag-2.jpg']
    library.save_search(folder, 'claude', ['Rossi', 'Neri'], [finding('pag-1.jpg', status='to_check')], files)
    library.save_search(folder, 'openrouter', ['Rossi'], [finding('pag-1.jpg')], ['pag-1.jpg', 'pag-3.jpg'])
    result = library.results(folder)
    assert [(f['id'], f['status'], f['read_by']) for f in result['findings']] == [('pag-1:rossi', 'confirmed', ['claude', 'openrouter'])]
    assert result['pages_read'] == {'Rossi': '1-3', 'Neri': '1-2'} and result['never_seen'] == ['Neri']
    library.save_search(folder, 'openrouter', ['Rossi'], [], ['pag-1.jpg'])  # the same reader changed its mind
    assert library.results(folder)['findings'][0]['status'] == 'to_check'
    assert library.results(folder, ['neri'])['findings'] == []
    with pytest.raises(InputError, match='Bruni'):
        library.results(folder, ['Bruni'])


def test_marks_survive_searches_and_do_not_mix(folder: Path) -> None:
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-1.jpg'), finding('pag-2.jpg')], ['pag-1.jpg', 'pag-2.jpg'])
    answer = run('mark', folder, 'no', 'pag-1:rossi', '--note', 'another town', '--format', 'json')
    assert json.loads(answer.stdout)['result']['marked'][0]['marks']['agent']['note'] == 'another town'
    run('mark', folder, 'yes', 'pag-1:rossi', '--by', 'user')
    again = json.loads(run('mark', folder, 'no', 'pag-1:rossi', '--note', 'another town', '--format', 'json').stdout)
    assert again['result']['marked'][0]['previous']['mark'] == 'no'
    assert library.already_read(folder, 'claude', ['Rossi']) == {'pag-1.jpg', 'pag-2.jpg'} and not library.already_read(folder, 'claude', ['Neri'])
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-1.jpg'), finding('pag-2.jpg')], ['pag-1.jpg', 'pag-2.jpg'])
    marks = library.results(folder)['findings'][0]['marks']
    assert (marks['agent']['mark'], marks['user']['mark']) == ('no', 'yes')
    left = json.loads(run('results', folder, '--unmarked', '--format', 'json').stdout)['result']['findings']
    assert [f['id'] for f in left] == ['pag-2:rossi']
    run('mark', folder, 'clear', 'pag-1:rossi')
    assert list(library.results(folder)['findings'][0]['marks']) == ['user']
    wrong = run('mark', folder, 'yes', 'pag-1:rossi', 'pag-9:rossi', '--format', 'json')
    assert wrong.exit_code == 1 and json.loads(wrong.stdout)['error']['code'] == 'unknown_id' and 'pag-9' in wrong.stdout


def test_parallel_marks_are_all_kept(folder: Path) -> None:
    names = [f'pag-{n}.jpg' for n in range(30)]
    library.save_search(folder, 'claude', ['Rossi'], [finding(n) for n in names], names)
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda n: library.mark(folder, [library.finding_id(n, 'Rossi')], 'yes', 'agent'), names))
    assert all(f['marks'] for f in library.results(folder)['findings'])


def test_a_file_being_replaced_is_read_again(folder: Path, monkeypatch) -> None:
    library.remember(folder)
    real, denied = Path.read_text, []

    def read_text(self, *args, **kwargs):
        if len(denied) < 3:
            denied.append(self)
            raise PermissionError(13, 'Permission denied')
        return real(self, *args, **kwargs)

    monkeypatch.setattr('antenati.filesystem._IS_WINDOWS', True)
    monkeypatch.setattr(Path, 'read_text', read_text)
    assert library.registers()[0]['folder'] == str(folder.resolve())


def test_list_and_csv(folder: Path, tmp_path: Path) -> None:
    assert 'No registers yet' in run('register', 'list').output
    library.remember(folder)
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-2.jpg')], ['pag-2.jpg'])
    (register,) = json.loads(run('register', 'list', '--format', 'json').stdout)['result']['registers']
    assert (register['title'], register['pages'], register['confirmed'], register['unmarked'], register['exists']) == ('register', 3, 1, 1, True)
    assert run('results', folder, '-o', tmp_path / 'r.csv').exit_code == 0
    with (tmp_path / 'r.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert [(r['person'], r['others'], r['page']) for r in rows] == [
        ('Anna Rossi', 'Ugo Rossi (padre); Pio Neri (sposo)', '2'),
        ('Ugo Rossi', 'Anna Rossi (sposa); Pio Neri (sposo)', '2'),
    ]


def test_unknown_register(folder: Path) -> None:
    answer = run('results', folder, '--format', 'json')
    assert answer.exit_code == 1 and json.loads(answer.stdout)['error']['code'] == 'unknown_register'


@pytest.mark.parametrize(
    ('args', 'code', 'exit_code'),
    [
        (['search', 'nowhere', 'Rossi'], 'bad_arguments', 2),
        (['search', '.', 'Rossi', '--with', 'foo'], 'unknown_service', 2),
        (['search', '.', 'Re'], 'bad_surname', 2),
        (['search', 'register', 'Rossi'], 'confirmation_required', 1),
        (['search', 'register', 'Rossi', '--pages', '9'], 'bad_pages', 1),
        (['search', 'register', 'Rossi', '--yes'], 'missing_key', 1),
        (['https://example.org/x', '--pages', '3-2'], 'bad_arguments', 2),
        (['https://example.org/x'], 'url_trust', 1),
    ],
)
def test_errors_are_json(folder: Path, monkeypatch, capsys, args: list[str], code: str, exit_code: int) -> None:
    monkeypatch.chdir(folder.parent)
    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    monkeypatch.setattr(sys, 'argv', ['antenati', *args, '--format', 'json'])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    out = capsys.readouterr().out
    assert stopped.value.code == exit_code and json.loads(out)['error']['code'] == code and out.count('\n') == 1


def test_page_range() -> None:
    assert [cli._page_range(x) for x in ('20-40', '20', '20-')] == [(19, 40), (19, 20), (19, None)]


def test_no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    from antenati.search import cli_tools

    for variable in cli_tools._BILLING['claude']:
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(cli_tools, 'quota_windows', lambda _tool: [{'utilization': 0.9, 'resetsAt': time.time() + 600}])
    with pytest.raises(QuotaReached) as reached:
        wait_for_quota('claude', wait=False)
    assert 600 < reached.value.resume_at - time.time() < 700


def test_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('OPENROUTER_API_KEY', 'secret')
    monkeypatch.setattr(readiness.cli_tools.shutil, 'which', lambda _tool: None)
    with responses.RequestsMock() as mock:
        mock.get('https://openrouter.ai/api/v1/key', json={'data': {'limit_remaining': 3.5}})
        ready = run('check', 'openrouter', '--format', 'json')
    assert ready.exit_code == 0 and json.loads(ready.stdout)['result']['services'][0]['credit_usd'] == 3.5 and 'secret' not in ready.output
    missing = run('check', 'claude')
    assert missing.exit_code == 1 and 'Install it' in missing.output


def test_places_of_another_reader_are_kept(folder: Path) -> None:
    box = [[0.1, 0.1, 0.2, 0.12]]
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-2.jpg')], ['pag-2.jpg'])
    library.save_search(folder, 'codex', ['Rossi'], [{**finding('pag-2.jpg'), 'places': box}], ['pag-2.jpg'])
    assert library.results(folder)['findings'][0]['places'] == box


def test_a_lighter_search_takes_nothing_away(folder: Path) -> None:
    box = [[0.1, 0.1, 0.2, 0.12]]
    quick = {**finding('pag-2.jpg', status='to_check'), 'reread': False}
    files = ['pag-1.jpg', 'pag-2.jpg']
    library.save_search(folder, 'claude', ['Rossi'], [quick], files)
    assert library.already_read(folder, 'claude', ['Rossi'], quick=True) == set(files)
    assert library.already_read(folder, 'claude', ['Rossi']) == {'pag-1.jpg'}  # the other was never read again

    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-2.jpg')], files)
    library.save_places(folder, 'claude', 'pag-2.jpg', {'Rossi': box, 'Neri': box})
    for later in (quick, finding('pag-2.jpg')):
        library.save_search(folder, 'claude', ['Rossi'], [later], files)
        [kept] = library.results(folder)['findings']
        assert (kept['status'], kept['places']) == ('confirmed', box)


def downloaded(folder: Path, source: str) -> None:
    images = [{'filename': f'pag-{n}.jpg', 'canvas_id': f'https://{source}/{n}', 'label': ''} for n in range(1, 4)]
    (folder / '.antenati-index.json').write_text(json.dumps({'manifest_url': f'https://{source}', 'images': images}), encoding='utf-8')


def results_of(folder: Path) -> list[tuple]:
    return [(f['id'], f['marks'].get('user', {}).get('mark'), Path(f['path']).parent) for f in library.results(folder)['findings']]


def searched(folder: Path) -> None:
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-1.jpg')], ['pag-1.jpg'])
    library.mark(folder, ['pag-1:rossi'], 'yes', 'user')


def test_a_forgotten_register_comes_back_with_its_results(folder: Path) -> None:
    searched(folder)
    assert run('register', 'forget', folder).exit_code == 0 and library.registers() == [] and (folder / 'pag-1.jpg').exists()
    assert json.loads(run('register', 'add', folder, '--format', 'json').stdout)['result']['register']['confirmed'] == 1
    assert results_of(folder) == [('pag-1:rossi', 'yes', folder)]
    register = library.register_id(folder)
    assert run('register', 'forget', register, '--delete-results', '--format', 'json').exit_code == 0
    assert run('register', 'forget', register, '--format', 'json').exit_code == 1  # nothing is left
    run('register', 'add', folder)
    assert results_of(folder) == []


def test_a_moved_download_is_recognised_by_itself(folder: Path) -> None:
    downloaded(folder, 'viareggio')
    searched(folder)
    moved = folder.rename(folder.with_name('moved'))
    [missing] = library.registers()
    assert not missing['exists'] and (missing['title'], missing['pages']) == ('register', 3)  # what was known of it
    assert results_of(moved) == [('pag-1:rossi', 'yes', moved)]
    [found] = library.registers()
    assert found['exists'] and found['folder'] == str(moved)


def test_a_moved_folder_of_photos_is_found_by_hand(folder: Path) -> None:
    searched(folder)
    moved, other = folder.rename(folder.with_name('moved')), folder.with_name('other')
    library.remember(moved)  # already added again, and judged there
    library.save_search(moved, 'claude', ['Neri'], [finding('pag-2.jpg', 'Neri')], ['pag-2.jpg'])
    assert len(library.registers()) == 2
    other.mkdir()
    (other / 'letter.jpg').touch()
    refused = run('register', 'relocate', folder, other, '--format', 'json')
    assert refused.exit_code == 1 and json.loads(refused.stdout)['error']['code'] == 'other_register'
    assert run('register', 'relocate', folder, moved).exit_code == 0
    assert results_of(moved) == [('pag-1:rossi', 'yes', moved), ('pag-2:neri', None, moved)] and len(library.registers()) == 1


def test_another_register_is_not_taken_for_the_moved_one(folder: Path) -> None:
    downloaded(folder, 'viareggio')
    searched(folder)
    other = folder.rename(folder.with_name('other'))
    downloaded(other, 'lucca')  # same file names, another register
    with pytest.raises(InputError, match='another register'):
        library.relocate(library.register_id(folder), other)
    library.remember(other)
    assert len(library.registers()) == 2


def partial(folder: Path, source: str = 'antenati.example/r', whole: int = 6) -> None:
    """A register of which only pages 1 to 3 were downloaded, but as pages 4 to 6."""
    downloaded(folder, source)
    canvases = [{'@id': f'https://{source}/{n - 3 if n > 3 else -n}'} for n in range(1, whole + 1)]
    (folder / '.antenati-manifest.json').write_text(json.dumps({'sequences': [{'canvases': canvases}]}), encoding='utf-8')


def test_pages_keep_the_numbers_of_the_whole_register(folder: Path) -> None:
    from antenati.search.pages import load_pages, select_pages

    partial(folder)
    pages = load_pages(folder)
    assert [(p.number, p.path.name) for p in pages] == [(4, 'pag-1.jpg'), (5, 'pag-2.jpg'), (6, 'pag-3.jpg')]
    assert [p.number for p in select_pages(pages, '1-5')] == [4, 5]
    with pytest.raises(InputError, match='4-6'):
        select_pages(pages, '1-3')
    library.save_search(folder, 'claude', ['Rossi'], [finding('pag-2.jpg')], ['pag-1.jpg', 'pag-2.jpg'])
    result = library.results(folder)
    assert (result['pages_read'], result['pages_missing'], result['findings'][0]['page']) == ({'Rossi': '4-5'}, {'Rossi': '6'}, 5)
    [row] = library.registers()
    assert (row['pages'], row['total'], row['partly_read'], row['to_judge']) == (3, 6, ['Rossi'], 1)


def test_an_interrupted_search_is_remembered(folder: Path) -> None:
    files = ['pag-1.jpg', 'pag-2.jpg', 'pag-3.jpg']
    library.begin_search(folder, 'claude', ['Rossi'], files)
    library.save_search(folder, 'claude', ['Rossi'], [], files[:1])
    [left] = library.results(folder)['unfinished']
    assert (left['reader'], left['surnames'], left['pages'], left['quick']) == ('claude', ['Rossi'], '2-3', False)
    library.save_search(folder, 'claude', ['Rossi'], [], files[1:])
    assert library.results(folder)['unfinished'] == []
    library.begin_search(folder, 'codex', ['Rossi'], files)
    library.drop_request(folder)
    assert library.results(folder)['unfinished'] == []


def test_several_interrupted_searches_are_kept(folder: Path) -> None:
    library.begin_search(folder, 'claude', ['Rossi'], ['pag-1.jpg', 'pag-2.jpg'])
    library.begin_search(folder, 'claude', ['Verdi'], ['pag-1.jpg'])
    library.begin_search(folder, 'claude', ['Rossi'], ['pag-3.jpg'])  # the same search, on other pages
    assert [(r['surnames'], r['pages']) for r in library.results(folder)['unfinished']] == [(['Verdi'], '1'), (['Rossi'], '1-3')]
    assert library.registers()[0]['unfinished']
    library.drop_request(folder, 0)
    assert [r['surnames'] for r in library.results(folder)['unfinished']] == [['Rossi']]
    library.save_search(folder, 'claude', ['Rossi'], [], ['pag-1.jpg', 'pag-2.jpg', 'pag-3.jpg'])
    assert not library.registers()[0]['unfinished']


def test_a_register_taken_off_the_list_can_be_put_back(folder: Path) -> None:
    searched(folder)
    register = library.register_id(folder)
    library.forget(register)
    assert library.registers() == []
    library.restore(register)
    assert [r['id'] for r in library.registers()] == [register] and results_of(folder)[0][1] == 'yes'


def test_a_damaged_file_is_shown_and_never_deleted(folder: Path) -> None:
    library.remember(folder)
    register = library.register_id(folder)
    [path] = (library.user_data_dir() / 'registers').glob('*.json')
    path.write_text('{"folder": ', encoding='utf-8')
    [row] = library.registers()
    assert row['damaged'] and row['id'] == register
    library.forget(register)
    assert library.registers() == [] and path.with_suffix('.damaged').read_text(encoding='utf-8') == '{"folder": '


def test_where_a_register_came_from(folder: Path) -> None:
    library.remember(folder)
    with pytest.raises(InputError) as refused:
        library.origin(library.register_id(folder))
    assert refused.value.code == 'no_origin'


def test_keys_are_kept_in_the_credential_store(monkeypatch: pytest.MonkeyPatch) -> None:
    from antenati.search import keys

    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    saved = runner.invoke(search_cli.app, ['key', 'save', '--format', 'json'], input='sk-secret\n')
    assert saved.exit_code == 0 and 'sk-secret' not in saved.output, saved.output
    assert keys.find('openrouter') == ('sk-secret', 'saved')
    monkeypatch.setenv('OPENROUTER_API_KEY', 'other')
    assert keys.find('openrouter') == ('other', 'environment')
    monkeypatch.delenv('OPENROUTER_API_KEY')
    assert json.loads(run('key', 'delete', '--format', 'json').stdout)['result']['deleted']
    assert keys.find('openrouter') is None


def place_in_archive(folder: Path, context: str, kind: str, year: str) -> None:
    entries = {'Contesto archivistico': context, 'Tipologia': kind, 'Titolo': year}
    metadata = [{'label': k, 'value': v} for k, v in entries.items()]
    (folder / '.antenati-manifest.json').write_text(json.dumps({'metadata': metadata}), encoding='utf-8')


def test_registers_are_placed_as_on_the_portal_and_can_be_chosen(tmp_path: Path) -> None:
    folders = [tmp_path / name for name in ('a', 'b', 'photos')]
    for folder in folders:
        folder.mkdir()
        for number in (1, 2):
            (folder / f'pag-{number}.jpg').touch()
    place_in_archive(folders[0], 'Archivio di Stato di Nord > Stato civile (1815-1865) > Borgo', 'Nati', '1820')
    place_in_archive(folders[1], 'Archivio di Stato di Sud > Stato civile italiano > Borgo', 'Morti', '1870')
    for folder in folders:
        library.remember(folder)
    library.save_search(folders[0], 'claude', ['Rossi'], [], ['pag-1.jpg'])

    row = library.describe(library.register_id(folders[0]))
    assert (row['context'], row['kind'], row['year']) == (['Archivio di Stato di Nord', 'Stato civile (1815-1865)', 'Borgo'], 'Nati', '1820')
    assert library.describe(library.register_id(folders[2]))['context'] == []

    def chosen(*args: str, **kwargs: object) -> set[str]:
        return {Path(r['folder']).name for r in library.matching(*args, **kwargs)}

    assert chosen(place='borgo') == {'a', 'b'} and chosen(archive='sud') == {'b'} and chosen(place='phot') == {'photos'}
    assert chosen(only=['never_searched']) == {'b', 'photos'} and chosen(only=['partly_read']) == {'a'} and chosen(archive='sud', only=['partly_read']) == set()

    # Its place is still known when the folder is gone.
    folders[0].rename(tmp_path / 'elsewhere')
    assert library.describe(library.register_id(folders[0]))['context'][-1] == 'Borgo'


def test_a_surname_over_all_the_registers(tmp_path: Path) -> None:
    folders = {name: tmp_path / name for name in ('found', 'whole', 'part', 'never')}
    for folder in folders.values():
        folder.mkdir()
        for number in (1, 2):
            (folder / f'pag-{number}.jpg').touch()
        library.remember(folder)
    everything = ['pag-1.jpg', 'pag-2.jpg']
    library.save_search(folders['found'], 'claude', ['De Luca'], [finding('pag-1.jpg', 'De Luca')], everything)
    library.save_search(folders['whole'], 'claude', ['de luca'], [], everything)
    library.save_search(folders['part'], 'claude', ['De Luca'], [], everything[:1])
    result = library.surname('DE LUCA')
    names = {key: [Path(r['folder']).name for r in rows] for key, rows in result.items() if key != 'surname'}
    assert names == {'found': ['found'], 'not_seen': ['whole'], 'partly_read': ['part'], 'never_searched': ['never']}
    assert len(library.surnames()) == 1  # written in two ways, but one surname


def test_a_mark_may_say_which_people(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    findings = [{'id': 'pag-1:rossi', 'marks': {}, 'acts': [{'people': [{'name': 'Anna Rossi'}, {'name': 'Pia Rossi'}]}, {'people': [{'name': 'Ugo Rossi'}]}]}]
    assert library._right(findings) == 0
    findings[0]['marks'] = {'user': {'mark': 'yes'}}
    assert library._right(findings) == 1  # nobody said who
    findings[0]['marks'] = {'user': {'mark': 'yes', 'people': ['Anna Rossi', 'Ugo Rossi']}}
    assert library._right(findings) == 2
    findings[0]['marks'] = {'agent': {'mark': 'yes'}}
    assert library._right(findings) == 0


def test_people_with_the_same_name_are_told_apart(folder: Path) -> None:
    two = finding('pag-1.jpg')
    two['acts'] = [{**two['acts'][0], 'number': n, 'people': [{'name': 'Anna Rossi', 'role': None}]} for n in ('5', '6', None)]
    library.save_search(folder, 'claude', ['Rossi'], [two], ['pag-1.jpg'])
    ids = [p['id'] for act in library.results(folder)['findings'][0]['acts'] for p in act['people']]
    assert ids == ['Anna Rossi (5)', 'Anna Rossi (6)', 'Anna Rossi (?)']
    marked = library.mark(folder, ['pag-1:rossi'], 'yes', 'user', people=['Anna Rossi (6)'])[0]
    assert marked['marks']['user']['people'] == ['Anna Rossi (6)']
    with pytest.raises(InputError, match='Anna Rossi'):
        library.mark(folder, ['pag-1:rossi'], 'yes', 'user', people=['Anna Rossi'])


@pytest.mark.parametrize('ranges', ['2-3', '2\u20133', '3-2', '2 3', '2; 3', ' 2 - 3 '])
def test_page_ranges_as_people_write_them(folder: Path, ranges: str) -> None:
    from antenati.search.pages import load_pages, select_pages

    assert [p.number for p in select_pages(load_pages(folder), ranges)] == [2, 3]


def test_folders_left_by_the_tools_are_removed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from antenati.search import cli_tools

    monkeypatch.setattr(cli_tools.tempfile, 'tempdir', str(tmp_path))
    old, full, new = (tmp_path / f'{cli_tools.WORKSPACE}{n}' for n in ('old', 'full', 'new'))
    for folder in (old, full, new):
        folder.mkdir()
    (full / 'page.jpg').touch()
    for folder in (old, full):
        os.utime(folder, (0, 0))
    with cli_tools.workspace() as mine:
        assert Path(mine).is_dir()
    assert {p.name for p in tmp_path.iterdir()} == {full.name, new.name}
