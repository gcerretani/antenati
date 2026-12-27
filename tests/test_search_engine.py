"""The search engine: the whole chain with fake models, and real services simulated by a local server."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from antenati import search as ns
from antenati.search import engines, pipeline, prompts
from antenati.search.engines import Answer, Cancelled, ChatService, EngineError, FatalEngineError, Question
from antenati.search.reading import match, near

R = ns.Recipe(search='s1', search_also='s2', read='r1', read_bands=1, second='r2', second_bands=1)


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / 'reg'
    d.mkdir()
    for i in range(1, 13):
        Image.new('RGB', (60, 40), (i * 10, 0, 0)).save(d / f'pag{i}.png')
    return d


class Models:
    """`script(model, page)` -> answer. The page is recognised by its colour."""

    def __init__(self, script, cost=0.01):
        self.script, self.cost, self.asked, self.lock = script, cost, [], threading.Lock()

    def ask(self, q, cancel=None):
        import io

        page = round(Image.open(io.BytesIO(q.images[0])).convert('RGB').getpixel((5, 5))[0] / 10)
        with self.lock:
            self.asked.append((q.model, page, q.text))
        out = self.script(q.model, page)
        if isinstance(out, Exception):
            raise out
        if isinstance(out, list):
            out = {'found': [{'query': x, 'status': 'present', 'written_as': x} for x in out]} if q.name == 'search_compact' else {'lines': out}
        return Answer(out, self.cost)


def by_page(report):
    return {p.page.number: p for p in report.pages}


def test_chain_confirms_blindly_and_never_discards(folder):
    lines = {('r1', 2): ['7 | 3 maggio | nascita | nato: Rofsi, Anna; padre: Neri, Ugo'], ('r2', 5): ['1 | | morte | defunto: Rossi, Pia']}
    found = {('s1', 2): ['Rossi'], ('s2', 5): ['Rossi'], ('s1', 7): ['Rossi'], ('s2', 9): ['Rossi']}
    lines[('r1', 9)] = ['1 | | morte | defunto: Rosci, Pia']
    m = Models(lambda model, page: (found if model[0] == 's' else lines).get((model, page), []))
    seen = []
    rep = ns.search(ns.load_pages(folder), ['Rossi', ' rossi ', 'Verdi'], m, R, on_page=lambda r, rep: seen.append((r.page.number, len(rep.pages))))
    pages = by_page(rep)
    assert list(pages) == list(range(1, 13)) and [n for _, n in seen] == list(range(1, 13)) and rep.surnames == ['Rossi', 'Verdi']
    f = pages[2].findings[0]
    assert (f.status, f.confirmed_by, f.records[0]['person'], f.records[0]['role']) == ('confirmed', 'r1', 'Anna Rofsi', 'nato')
    assert pages[5].findings[0].confirmed_by == 'r2'
    assert pages[7].findings[0].status == 'to_check' and pages[7].blank
    assert pages[9].findings[0].near[0]['person'] == 'Pia Rosci' and not pages[9].blank
    assert [p.page.number for p, _ in rep.findings('to_check')] == [9, 7]
    assert rep.not_found() == ['Verdi'] and not rep.unread and rep.stopped is None
    # the readers do not know what is wanted, and see only the flagged pages
    readers = [(mod, page, text) for mod, page, text in m.asked if mod[0] == 'r']
    assert not any('Rossi' in t or 'Verdi' in t for _, _, t in readers)
    assert sorted(x[:2] for x in readers) == [('r1', 2), ('r1', 5), ('r1', 7), ('r1', 9), ('r2', 5), ('r2', 7), ('r2', 9)]
    assert rep.questions == len(m.asked) and rep.cost == pytest.approx(0.01 * len(m.asked))
    assert rep.complete


def test_similar_reading_is_not_a_confirmation(folder):
    """One letter of difference is worth showing, but may be another family."""
    names = {1: 'Ferrelti, Emilio', 2: 'Feretti, Emilio', 3: 'Ferrelti, Emilio; padre: Ferretti, Ugo', 4: 'Neri, Ugo'}
    m = Models(lambda model, page: ['Ferretti'] if model == 's1' else [f'1 | | nascita | testimone: {names[page]}'] if model[0] == 'r' else [])
    rep = ns.search(ns.load_pages(folder)[:4], ['Ferretti'], m, R)
    f = {n: p.findings[0] for n, p in by_page(rep).items()}
    assert [f[n].status for n in (1, 2, 3, 4)] == [ns.SIMILAR, ns.CONFIRMED, ns.CONFIRMED, ns.TO_CHECK]
    assert f[1].records[0]['person'] == 'Emilio Ferrelti' and f[1].confirmed_by is None
    assert [r['person'] for r in f[3].records] == ['Ugo Ferretti']  # with a right reading, the similar one is useless
    assert ('r2', 1) not in [x[:2] for x in m.asked]  # as in the measured chain, no second reading is paid for
    assert [p.page.number for p, _ in rep.findings(ns.SIMILAR)] == [1] and rep.not_found() == []


@pytest.mark.parametrize(
    'wanted, surname, given, found',
    [
        ('Giovani', 'Giovanni', 'Fofi', False),  # given name and surname swapped by the reader
        ('Giovani', 'Di Giovanni', '', False),
        ('Rossi', 'Rosa', 'Neri', False),
        ('Giovani', 'Giovani', 'Giovanni', True),
        ('Giovani', 'Giovanni Giovani', '', True),
        ('Giovanni', 'Giovanni', 'Ugo', True),
        ('Di Giovanni', 'Di Giovanni', 'Ugo', True),
        ('Digiovanni', 'Di Giovanni', 'Ugo', True),
        ('Rossi', 'Rofsi', 'Rosa', True),
    ],
)
def test_given_name_is_not_a_surname(wanted, surname, given, found):
    recs = [{'persons': [{'surname': surname, 'given': given, 'role': 'testimone'}]}]
    assert bool(match(recs, wanted)) == found
    assert found or surname == 'Di Giovanni' or near(recs, wanted)  # still left to check


def test_unread_pages_are_never_called_empty(folder):
    (folder / 'pag3.png').write_bytes(b'broken')
    m = Models(lambda model, page: EngineError('ko') if (model, page) == ('s2', 4) else ['Rossi'] if (model, page) == ('s1', 4) else [])
    rep = ns.search(ns.load_pages(folder), ['Rossi'], m, R)
    assert [p.page.number for p in rep.unread] == [3, 4] and all(p.error for p in rep.unread)
    assert by_page(rep)[4].findings[0].status == 'to_check'


@pytest.mark.parametrize('reply', [{}, {'found': None}, {'other': []}])
def test_malformed_answer_is_not_a_negative(folder, reply):
    rep = ns.search(ns.load_pages(folder)[:3], ['Rossi'], Models(lambda *_: reply), R)
    assert len(rep.unread) == 3


def test_failed_verification_leaves_the_finding(folder):
    m = Models(lambda model, page: ['Rossi'] if model[0] == 's' else EngineError('ko', 0.5))
    rep = ns.search(ns.load_pages(folder)[:1], ['Rossi'], m, R)
    f = rep.pages[0].findings[0]
    assert f.status == 'to_check' and not f.read and not rep.pages[0].blank and rep.pages[0].error == 'ko'
    assert rep.cost == pytest.approx(1.02)  # useless answers are paid for too


def test_limits_and_fatal_errors_stop_everything(folder):
    pages = ns.load_pages(folder)
    rep = ns.search(pages, ['Rossi'], Models(lambda *_: [], cost=0.1), R, max_cost=0.35, workers=1)
    assert rep.stopped == 'spending limit reached' and rep.questions == 4 and len(rep.unread) == 10
    m = Models(lambda *_: FatalEngineError('wrong key'))
    rep = ns.search(pages, ['Rossi'], m, R, workers=1)
    assert rep.stopped == 'wrong key' and len(m.asked) == 1 and len(rep.unread) == 12
    m = Models(lambda *_: EngineError('down'))
    rep = ns.search(pages, ['Rossi'], m, R, workers=1)
    assert 'down' in rep.stopped and len(m.asked) == pipeline.MAX_FAILURES
    rep = ns.search(pages, ['Rossi'], Models(lambda *_: [], cost=None), R)
    assert not rep.cost_known


def test_cancel(folder):
    cancel = threading.Event()
    rep = ns.search(ns.load_pages(folder), ['Rossi'], Models(lambda *_: []), R, workers=1, cancel=cancel, on_page=lambda *_: cancel.set())
    assert rep.stopped == 'cancelled' and 1 <= 12 - len(rep.unread) < 12
    m = Models(lambda *_: [])

    def broken(*_):
        raise RuntimeError('window closed')

    with pytest.raises(RuntimeError):
        ns.search(ns.load_pages(folder), ['Rossi'], m, R, workers=1, on_page=broken)
    assert len(m.asked) < 24


def test_decoys_are_hidden_from_results(folder):
    m = Models(lambda model, page: ['Bianchi'] if model == 'x' else [])
    rep = ns.search(ns.load_pages(folder)[:2], ['Rossi'], m, ns.Recipe.single('x'))
    assert 'Bianchi' in m.asked[0][2] and not any(p.findings for p in rep.pages)
    m = Models(lambda *_: [])
    ns.search(ns.load_pages(folder)[:1], ['Rossi'], m, ns.Recipe(search='claude-cli/sonnet', decoys=True))
    assert 'Bianchi' not in m.asked[0][2]


def test_surnames_and_pages(folder, tmp_path):
    assert ns.clean_surnames(['De  Luca', 'de luca', '', "D'Àngelo"]) == ['De Luca', "D'Àngelo"]
    for bad in ([], [' '], ['Re'], ['Rossi, Verdi'], ['Иванов']):
        with pytest.raises(ValueError):
            ns.clean_surnames(bad)
    assert [p.label for p in ns.load_pages(folder)][:3] == ['pag1', 'pag2', 'pag3']
    (folder / '.antenati-index.json').write_text(
        json.dumps({'images': [{'filename': 'pag2.png', 'label': 'c. 1', 'canvas_id': 'id'}, {'filename': '../../secret.png'}]})
    )
    a, b = ns.load_pages(folder)
    assert (a.label, a.canvas_id, a.number) == ('c. 1', 'id', 1) and b.path == folder / 'secret.png'
    rep = ns.search([a, b], ['Rossi'], Models(lambda *_: []), R)
    assert [p.page.number for p in rep.unread] == [2]
    (folder / '.antenati-index.json').write_text('{}')
    with pytest.raises(ValueError):
        ns.load_pages(folder)


# --- services ---


@pytest.fixture
def server():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            s = self.server
            s.seen.append((self.path, self.headers.get('Authorization'), body))
            status, out, *more = s.replies.pop(0) if len(s.replies) > 1 else s.replies[0]
            data = json.dumps(out).encode()
            self.send_response(status)
            for k, v in (more[0] if more else {}).items():
                self.send_header(k, v)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(('127.0.0.1', 0), H)
    s.seen, s.replies = [], []
    s.url = f'http://127.0.0.1:{s.server_port}/v1'
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def ok(data, **usage):
    return 200, {
        'model': 'real',
        'usage': {'prompt_tokens': 5, 'completion_tokens': 2, **usage},
        'choices': [{'message': {'content': json.dumps(data)}, 'finish_reason': 'stop'}],
    }


Q = Question('model', prompts.SYSTEM, 'text', (b'jpeg',), prompts.SEARCH_COMPACT_SCHEMA, 'search_compact', 4000)


@pytest.fixture
def no_wait(monkeypatch):
    class Now(threading.Event):
        def wait(self, timeout=None):
            return self.is_set()

    return Now()


def test_generic_service_and_cache(server, tmp_path, no_wait):
    server.replies = [ok({'found': []}, cost=0.02)]
    e = ns.Engine(ChatService(server.url + '/', 'secret'), cache=tmp_path / 'c')
    a, b = e.ask(Q, no_wait), e.ask(Q, no_wait)
    assert (a.cost, a.cached, a.model) == (0.02, False, 'real') and (b.data, b.cost, b.cached) == ({'found': []}, 0.0, True)
    path, auth, body = server.seen[0]
    assert len(server.seen) == 1 and path == '/v1/chat/completions' and auth == 'Bearer secret'
    assert body['reasoning_effort'] == 'low' and body['response_format']['json_schema']['strict'] and body['max_tokens'] == 4000
    assert not any('secret' in p.read_text() for p in (tmp_path / 'c').iterdir())
    ns.Engine(ChatService(server.url.replace('127.0.0.1', 'localhost'), 'k'), cache=tmp_path / 'c').ask(Q, no_wait)
    assert len(server.seen) == 2  # another service does not reuse the answers


def test_adapts_to_services_that_refuse_parameters(server, no_wait):
    def bad(m):
        return 400, {'error': {'message': m}}

    server.replies = [
        bad('Unknown parameter: reasoning_effort'),
        bad('Use max_completion_tokens instead of max_tokens'),
        bad('response_format json_schema unsupported'),
        ok({'found': []}),
    ]
    s = ChatService(server.url)
    assert s.ask(Q, no_wait).cost == 0  # on this computer: free
    last = server.seen[-1][2]
    assert server.seen[-1][1] is None and not {'reasoning_effort', 'max_tokens', 'response_format'} & set(last) and last['max_completion_tokens'] == 4000
    assert 'JSON Schema' in last['messages'][1]['content'][0]['text']
    s.ask(Q, no_wait)
    assert len(server.seen) == 5  # it remembers
    server.replies = [bad('temperature must be 1')] * 2
    with pytest.raises(EngineError):
        s.ask(Q, no_wait)
    assert len(server.seen) == 7


def test_service_errors(server, no_wait):
    s = ChatService(server.url, 'secret')
    for status, message, n in ((401, 'no secret', 1), (404, 'no model', 1), (400, 'API key not valid', 1), (402, 'credit', engines.ATTEMPTS)):
        server.seen.clear()
        server.replies = [(status, {'error': message})]
        with pytest.raises(FatalEngineError) as e:
            s.ask(Q, no_wait)
        assert len(server.seen) == n and 'secret' not in str(e.value)
    server.seen.clear()
    server.replies = [(503, {}), (429, {}), ok({'found': []})]
    assert s.ask(Q, no_wait).data == {'found': []} and len(server.seen) == 3
    server.replies = [(200, {'usage': {'cost': 0.3}, 'choices': [{'message': {'content': '{'}, 'finish_reason': 'length'}]})]
    with pytest.raises(EngineError) as e:
        s.ask(Q, no_wait)
    assert e.value.cost == 0.3
    no_wait.set()
    server.replies = [(503, {})]
    with pytest.raises(Cancelled):
        s.ask(Q, no_wait)


def test_key_and_images_never_follow_a_redirect(server, no_wait):
    server.replies = [(307, {}, {'Location': server.url + '/elsewhere'})]
    with pytest.raises(EngineError):
        ChatService(server.url, 'secret').ask(Q, no_wait)
    assert len(server.seen) == 1


@pytest.mark.parametrize('url', ['http://example.com/v1', 'ftp://localhost/v1', 'https://u:p@example.com/v1', 'https://', 'example.com/v1'])
def test_unsafe_addresses_are_refused(url):
    with pytest.raises(ValueError):
        ChatService(url, 'k')


def test_openrouter_uses_the_catalogue(monkeypatch):
    s = ChatService(api_key='k')
    s._catalogue = {'full': {'structured_outputs', 'response_format', 'reasoning', 'temperature'}, 'poor': {'response_format'}}
    full = s._payload(engines.replace(Q, model='full'))
    assert full['reasoning'] == {'effort': 'low'} and full['response_format']['type'] == 'json_schema' and 'reasoning_effort' not in full
    poor = s._payload(engines.replace(Q, model='poor'))
    assert poor['response_format'] == {'type': 'json_object'} and 'temperature' not in poor and 'JSON Schema' in poor['messages'][1]['content'][0]['text']
    with pytest.raises(FatalEngineError):
        s._payload(engines.replace(Q, model='invented'))


def test_cli_models_do_not_need_a_service(monkeypatch, no_wait):
    calls = []
    monkeypatch.setattr(engines.cli_tools, 'call', lambda model, *a: calls.append(model) or {**ok({'found': []}, cost=0.0)[1]})
    assert ns.Engine().ask(engines.replace(Q, model='claude-cli/sonnet'), no_wait).cost == 0
    with pytest.raises(FatalEngineError):
        ns.Engine().ask(Q, no_wait)
    assert calls == ['claude-cli/sonnet']


def test_missing_tool_stops_at_once(monkeypatch, no_wait):
    monkeypatch.setattr(engines.cli_tools.shutil, 'which', lambda c: None)
    monkeypatch.setattr(engines.cli_tools, 'wait_for_quota', lambda *_: None)
    with pytest.raises(FatalEngineError, match='claude not found'):
        ns.Engine().ask(engines.replace(Q, model='claude-cli/sonnet'), no_wait)


def test_places_help_the_eye_and_change_nothing(folder):
    def place(surname, left, right, written='x'):
        return {'surname': surname, 'written_as': written, 'left': left, 'top': 100, 'right': right, 'bottom': 120}

    def script(model, page):
        if model == 'place':
            return (
                EngineError('HTTP 503')
                if page == 3
                else {'places': [place('Rossi', 200, 300), place('Neri', 1, 9), place('Rossi', 10, 990), place('Rossi', 900, 1100), {'surname': 'Rossi'}]}
            )
        return ['Rossi'] if model == 's' else ['1 | | morte | defunto: Rossi, Pia']

    m = Models(script)
    pages = [p for p in ns.load_pages(folder) if p.number in (2, 3)]
    report = ns.search(pages, ['Rossi'], m, ns.Recipe(search='s', read='r', locate='place'), locate=True)
    assert report.complete
    assert [(p.findings[0].status, p.findings[0].places) for p in report.pages] == [('confirmed', [[0.2, 0.1, 0.3, 0.12]]), ('confirmed', [])]


def test_claude_points_in_pixels(folder):
    def script(model, page):
        return (
            {'found': [{'query': 'Rossi', 'status': 'present', 'written_as': 'Rofsi'}]}
            if model == 's'
            else {'places': [{'surname': '', 'written_as': 'Rofsi', 'left': 0, 'top': 0, 'right': 2, 'bottom': 2}]}
            if 'claude' in model
            else ['x']
        )

    m = Models(script)
    report = ns.search(ns.load_pages(folder)[:1], ['Rossi'], m, ns.Recipe(search='s', read='r', locate='claude-cli/x'), locate=True)
    width, height = Image.open(ns.load_pages(folder)[0].path).size
    text = next(t for model, _page, t in m.asked if 'claude' in model)
    assert f'{width} x {height} pixel' in text and 'Rossi (scritto Rofsi)' in text
    assert report.pages[0].findings[0].places == [[0.0, 0.0, round(2 / width, 4), round(2 / height, 4)]]


def test_steps_are_optional(folder):
    recipe = ns.Recipe(search='s', read='r', locate='place')

    def script(model, page):
        return ['Rossi'] if model == 's' else {'places': []} if model == 'place' else ['1 | | morte | defunto: Rossi, Pia']

    for options, asked, status in (
        ({'quick': True}, {'s'}, 'to_check'),
        ({'quick': True, 'locate': True}, {'s'}, 'to_check'),
        ({}, {'s', 'r'}, 'confirmed'),
        ({'locate': True}, {'s', 'r', 'place'}, 'confirmed'),
    ):
        m = Models(script)
        report = ns.search(ns.load_pages(folder)[:1], ['Rossi'], m, recipe, **options)
        assert report.complete and {model for model, _page, _text in m.asked} == asked, options
        assert report.pages[0].findings[0].status == status
        assert set(recipe.models_for(**options)) == asked


def test_one_page_can_be_located_later(folder):
    page = ns.load_pages(folder)[0]
    box = {'surname': 'Rossi', 'written_as': 'Rossi', 'left': 200, 'top': 100, 'right': 300, 'bottom': 120}
    recipe = ns.Recipe(search='s', locate='place')
    found = ns.locate(page, [('Rossi', 'Rossi'), ('Neri', 'Neri')], Models(lambda *_: {'places': [box]}), recipe)
    assert found == {'Rossi': [[0.2, 0.1, 0.3, 0.12]], 'Neri': []}
    with pytest.raises(ValueError, match='503'):
        ns.locate(page, [('Rossi', 'Rossi')], Models(lambda *_: EngineError('HTTP 503')), recipe)


def test_a_spending_limit_needs_a_price(monkeypatch):
    def limited():
        return {s for s in ns.SERVICE_NAMES if ns.Reader(s, ns.Recipe('m')).spending_limit}

    for name in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY'):
        monkeypatch.delenv(name, raising=False)
    before = limited()
    for name in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY'):
        monkeypatch.setenv(name, 'x')
    assert 'openrouter' in before and before <= {'openrouter'}
    assert limited() == {'openrouter', 'claude'}  # Codex never says what it charges
