# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Serves the page to the window, and to nobody else.

The server listens on this computer only. Other programs and web pages open in the browser could still reach it, so every
request needs a secret that only the window receives, and the exact address of the server as Host.
"""

from __future__ import annotations

import hmac
import json
import logging
import secrets
import threading
from functools import lru_cache
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageOps
from requests import RequestException

from antenati import library
from antenati.cli_json import error_code
from antenati.desktop.controller import Controller
from antenati.desktop.messages import catalog
from antenati.errors import AntenatiError
from antenati.i18n import get_language
from antenati.search import images, load_pages

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / 'static'
TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml'}
ACTIONS = {
    'state', 'set_settings', 'open_website', 'registers', 'choose_folder', 'add_folder', 'register', 'open_folder', 'mark', 'export', 'preview',
    'download', 'cancel_download', 'check', 'models', 'set_key', 'plan', 'search', 'cancel_search', 'locate', 'jobs',
}  # fmt: skip
MAX_BODY = 100_000
WIDTHS = (120, 2400, 0)  # thumbnail, screen, original size
POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'"


@lru_cache(maxsize=400)
def _thumbnail(path: str, _modified: float, width: int) -> bytes:
    with Image.open(path) as image:
        image.draft('RGB', (2 * width, 2 * width))  # JPEG can be decoded small, which is much faster
        return images.encode(ImageOps.exif_transpose(image).convert('RGB'), width, quality=70)


@lru_cache(maxsize=6)
def _picture(path: str, _modified: float, width: int) -> bytes:
    return images.encode(images.load(Path(path)), width or None, quality=88)


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = 'HTTP/1.1'
    _body_read = False

    def log_message(self, format: str, *args: Any) -> None:
        logger.debug(format, *args)

    def _send(self, status: int, body: bytes, kind: str, **headers: str) -> None:
        self.send_response(status)
        fixed = {
            'Content-Type': kind, 'Content-Length': str(len(body)), 'Cache-Control': 'no-store', 'Content-Security-Policy': POLICY,
            'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'Cross-Origin-Resource-Policy': 'same-origin',
        }  # fmt: skip
        for name, value in {**fixed, **{k.replace('_', '-'): v for k, v in headers.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: Any) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), 'application/json')

    def _refuse(self, status: int = 403) -> None:
        if self.command == 'POST' and (length := self.headers.get('Content-Length', '')).isdigit() and not self._body_read:
            self.rfile.read(min(int(length), MAX_BODY))  # otherwise the answer may be lost when the connection closes
        self._send(status, b'', 'text/plain', Connection='close')

    def _allowed(self) -> bool:
        if self.headers.get('Host') != self.server.host:
            return False
        cookie = SimpleCookie(self.headers.get('Cookie', '')).get('antenati')
        return cookie is not None and hmac.compare_digest(cookie.value.encode(), self.server.secret.encode())

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == '/enter':  # the first page the window opens
            given = parse_qs(url.query).get('key', [''])[0]
            if self.headers.get('Host') != self.server.host or not hmac.compare_digest(given.encode(), self.server.secret.encode()):
                return self._refuse()
            cookie = f'antenati={self.server.secret}; HttpOnly; SameSite=Strict; Path=/'
            return self._send(302, b'', 'text/plain', Location='/', Set_Cookie=cookie)
        if not self._allowed():
            return self._refuse()
        if url.path == '/messages':
            return self._json(200, {'language': get_language(), 'messages': catalog(get_language())})
        if url.path.startswith('/image/'):
            return self._image(url.path, parse_qs(url.query))
        name = 'index.html' if url.path == '/' else url.path[1:]
        if name not in self.server.files:
            return self._refuse(404)
        return self._send(200, (STATIC / name).read_bytes(), TYPES[Path(name).suffix])

    def _image(self, path: str, query: dict[str, list[str]]) -> None:
        """``/image/REGISTER/PAGE?width=120``: only pages of known registers, by number, so no path comes from the request."""
        try:
            _empty, _image, register, number = path.split('/')
            width = int(query.get('width', ['2400'])[0])
            page = next(p for p in load_pages(library.folder_of(register)) if p.number == int(number))
            if width not in WIDTHS:
                return self._refuse(400)
            render = _thumbnail if width == WIDTHS[0] else _picture
            body = render(str(page.path), page.path.stat().st_mtime, width)
        except (AntenatiError, ValueError, StopIteration, OSError):
            return self._refuse(404)
        return self._send(200, body, 'image/jpeg', Cache_Control='private, max-age=3600')

    def do_POST(self) -> None:
        self._body_read = False
        name = self.path.removeprefix('/api/')
        length = self.headers.get('Content-Length', '')
        # A form in another web page cannot send this content type without asking first.
        if not self._allowed() or self.headers.get('Content-Type') != 'application/json' or not length.isdigit() or int(length) > MAX_BODY:
            return self._refuse()
        body = self.rfile.read(int(length))
        self._body_read = True
        if name not in ACTIONS:
            return self._refuse(404)
        try:
            arguments = json.loads(body or b'{}')
            result = getattr(self.server.controller, name)(**arguments)
        except (AntenatiError, RequestException, OSError, ValueError, RuntimeError, TypeError) as e:
            logger.info('%s failed', name, exc_info=True)
            return self._json(400, {'error': {'code': error_code(e), 'message': str(e)}})
        except Exception as e:
            logger.exception('%s failed', name)
            return self._json(500, {'error': {'code': 'failed', 'message': f'{type(e).__name__}: {e}'}})
        return self._json(200, {'result': result})


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, controller: Controller):
        super().__init__(('127.0.0.1', 0), Handler)
        self.controller = controller
        self.secret = secrets.token_urlsafe(32)
        self.host = f'127.0.0.1:{self.server_port}'
        self.files = {p.name for p in STATIC.iterdir() if p.suffix in TYPES}

    @property
    def url(self) -> str:
        return f'http://{self.host}/enter?key={self.secret}'


def serve(controller: Controller) -> Server:
    server = Server(controller)
    threading.Thread(target=server.serve_forever, daemon=True, name='antenati-server').start()
    return server
