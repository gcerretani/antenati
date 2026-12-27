# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""The window: a web view of the operating system that shows the page served by `server`."""

from __future__ import annotations

import os
import sys
from typing import IO

from antenati.filesystem import user_data_dir


def _only_one() -> IO[bytes] | None:
    """A file that stays locked while the app is open, or None if another window has it. The system frees it even after a crash."""
    path = user_data_dir() / 'app.lock'
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = path.open('ab')
    try:
        if sys.platform == 'win32':
            import msvcrt

            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return None
    return file


def main() -> None:
    if '--version' in sys.argv[1:]:
        from antenati import __version__

        print(__version__)
        return
    # The window only shows pages of this computer. Without this, on Windows it first waits for the automatic proxy
    # configuration, which takes half a minute when a company server cannot be reached.
    os.environ.setdefault('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', '--no-proxy-server')
    import webview
    from webview.errors import WebViewException

    from antenati.desktop import settings
    from antenati.desktop.api import Api
    from antenati.desktop.messages import catalog
    from antenati.desktop.server import serve
    from antenati.i18n import get_language, set_language

    if (language := settings.load()['language']) != 'auto':
        set_language(language)
    words = catalog(get_language())
    if (alone := _only_one()) is None:  # two windows would send, and pay for, the same pages twice
        text = words['Antenati is already open in another window.']
        webview.create_window('Antenati', html=f'<p style="font: 16px system-ui; margin: 2em">{text}</p>', width=460, height=180)
        webview.start()
        return
    api = Api()
    server = serve(api)
    closing = {
        'global.quitConfirmation': words['A search or a download is in progress. Close anyway? What is already done is kept.'],
        'global.quit': words['Close'],
        'global.cancel': words['Cancel'],
    }
    window = webview.create_window('Antenati', server.url, width=1360, height=860, min_size=(800, 500), text_select=True, zoomable=True, localization=closing)
    assert window is not None

    def pick(kind: webview.FileDialog, save_filename: str = '') -> str | None:
        chosen = window.create_file_dialog(kind, save_filename=save_filename)
        return (chosen if isinstance(chosen, str) else chosen[0]) if chosen else None

    api.pick_folder = lambda: pick(webview.FileDialog.FOLDER)
    api.pick_file = lambda name: pick(webview.FileDialog.SAVE, save_filename=name)

    def ask_if_busy() -> None:
        window.confirm_close = api.busy()  # read by pywebview just after this event

    window.events.closing += ask_if_busy
    try:
        webview.start()
    except WebViewException as e:  # Linux without Qt or GTK
        sys.exit(f'The window cannot be opened: {e}\nOn Linux: pip install "antenati[qt]"')
    finally:
        api.close()
        server.shutdown()
        alone.close()
