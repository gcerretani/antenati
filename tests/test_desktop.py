# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The desktop app without its window: local server, actions and texts."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from string import Formatter

import pytest
import requests
from PIL import Image

from antenati import library
from antenati.desktop import searches, settings
from antenati.desktop.api import Api
from antenati.desktop.messages import MESSAGES
from antenati.desktop.server import STATIC, serve


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv('ANTENATI_NO_UPDATE_CHECK', '1')
    api = Api()
    server = serve(api)
    session = requests.Session()
    session.trust_env = False
    assert session.get(server.url).status_code == 200

    def call(action, **body):
        return session.post(f'http://{server.host}/api/{action}', json=body)

    yield api, server, session, call
    server.shutdown()
    server.server_close()


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / 'register'
    path.mkdir()
    for n in (1, 2):
        Image.new('RGB', (300, 400), 'white').save(path / f'pag-{n:02}.jpg')
    library.remember(path)
    return path


def test_every_text_is_translated_with_the_same_values():
    source = ''.join((STATIC / name).read_text(encoding='utf-8') for name in ('app.js', 'viewer.js'))
    used = set(re.findall(r"\bt\('((?:[^'\\]|\\.)*)'", source))
    assert used == {row[0] for row in MESSAGES}
    for row in MESSAGES:
        fields = [{f for _t, f, _s, _c in Formatter().parse(text) if f} for text in row]
        assert all(row) and fields.count(fields[0]) == 4, row[0]


def test_only_the_window_is_served(app, folder):
    _api, server, session, _call = app
    base = f'http://{server.host}'
    stranger = requests.Session()
    stranger.trust_env = False
    assert stranger.get(base + '/').status_code == 403
    assert stranger.get(base + '/enter?key=wrong').status_code == 403
    assert stranger.post(base + '/api/registers', json={}).status_code == 403
    assert session.get(base + '/', headers={'Host': 'evil.example'}).status_code == 403
    assert session.post(base + '/api/registers', data='{}', headers={'Content-Type': 'text/plain'}).status_code == 403
    assert session.post(base + '/api/close', json={}).status_code == 404
    assert session.get(base + '/../api.py').status_code == 404
    assert "default-src 'none'" in session.get(base + '/').headers['Content-Security-Policy']


def test_only_actions_can_be_called(app):
    _api, _server, _session, call = app
    for name in ('close', 'call', '__init__', 'pick_folder', 'downloads', 'nothing'):
        assert call(name).status_code == 404, name
    assert call('state').status_code == 200 and call('state', nonsense=1).status_code == 400


def test_images_come_only_from_known_registers(app, folder):
    _api, server, session, _call = app
    base, register = f'http://{server.host}/image', library.register_id(folder)
    reply = session.get(f'{base}/{register}/2?width=120')
    assert reply.status_code == 200 and reply.headers['Content-Type'] == 'image/jpeg'
    assert session.get(f'{base}/{register}/3').status_code == 404
    assert session.get(f'{base}/{"0" * 20}/1').status_code in (400, 404)
    assert session.get(f'{base}/{register}/1?width=77').status_code == 400


def test_register_plan_and_errors(app, folder, monkeypatch):
    _api, _server, _session, call = app
    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    register = call('registers').json()['result'][0]['id']
    assert [p['number'] for p in call('register', register=register).json()['result']['page_list']] == [1, 2]
    plan = call('plan', register=register, surnames=['Rossi'], reader='openrouter', pages='2').json()['result']
    assert plan['pages'] == 1 and plan['needs_key'] and plan['recipient']
    refused = call('search', register=register, surnames=['Rossi'], reader='openrouter')
    assert refused.status_code == 400 and refused.json()['error']['code'] == 'missing_key'
    assert call('plan', register='../../x', surnames=['Rossi'], reader='openrouter').json()['error']['code'] == 'unknown_register'
    assert call('open_website', url='https://evil.example/').status_code == 400
    assert call('open_website', url='file:///C:/').status_code == 400


def test_settings_are_kept_but_keys_are_not(app, tmp_path):
    api, _server, _session, call = app
    assert call('set_settings', max_cost=1).json()['result']['max_cost'] == 1.0
    assert call('set_settings', nonsense=1).status_code == 400
    api.searches.keys['openrouter'] = 'secret-key'
    call('set_settings', service='claude')
    saved = settings._file().read_text(encoding='utf-8')
    assert json.loads(saved)['service'] == 'claude' and 'secret-key' not in saved
    assert Api().state()['settings']['max_cost'] == 1.0


def test_search_runs_in_the_background_and_is_saved(app, folder, monkeypatch):
    from antenati.search import Report

    def search(pages, surnames, engine, recipe, **options):
        return Report(list(surnames))

    monkeypatch.setattr(searches, 'search', search)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'x')
    _api, _server, _session, call = app
    register = library.register_id(folder)
    assert call('search', register=register, surnames=['Rossi'], reader='openrouter').status_code == 200
    for _ in range(100):
        if (job := call('jobs').json()['result']['search'])['state'] != 'running':
            break
        time.sleep(0.02)
    assert job['state'] == 'done', job
    assert library.registers()[0]['surnames'] == ['Rossi']


def test_static_files_are_complete():
    assert {p.name for p in Path(STATIC).iterdir()} == {'index.html', 'app.css', 'app.js', 'viewer.js'}


def test_a_name_is_located_by_who_already_read_the_page(app, folder, monkeypatch):
    _api, _server, _session, call = app
    register, page = library.register_id(folder), searches.load_pages(folder)[0]
    found = {
        'id': library.finding_id(page.path.name, 'Rossi'), 'status': 'to_check', 'surname': 'Rossi', 'page': 1, 'path': str(page.path), 'label': '',
        'url': None, 'written_as': 'Rofsi', 'reread': False, 'maybe_blank': False, 'acts': [], 'near': [], 'places': [],
    }  # fmt: skip
    library.save_search(folder, 'openrouter', ['Rossi'], [found], [page.path.name])
    asked = []

    def locate(page, names, engine, recipe):
        asked.append((page.number, names))
        return {'Rossi': [[0.1, 0.1, 0.2, 0.12]]}

    monkeypatch.setattr(searches, 'locate', locate)
    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    assert call('locate', register=register, id=found['id']).json()['error']['code'] == 'missing_key' and not asked
    monkeypatch.setenv('OPENROUTER_API_KEY', 'x')
    assert call('locate', register=register, id=found['id']).json()['result'] is True
    assert asked == [(1, [('Rossi', 'Rofsi')])]
    assert library.results(folder)['findings'][0]['places'] == [[0.1, 0.1, 0.2, 0.12]]
    assert call('locate', register=register, id='x').json()['error']['code'] == 'unknown_id'
