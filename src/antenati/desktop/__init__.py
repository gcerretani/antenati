# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop app: a local web page in a window of its own, over the same engine as the command line."""

from __future__ import annotations

import os
import sys

__all__ = ['main']


def main() -> None:
    if '--version' in sys.argv[1:]:
        from antenati import __version__

        print(__version__)
        return
    # The window only shows pages of this computer. Without this, on Windows it first waits for the automatic proxy
    # configuration, which takes half a minute when a company server cannot be reached.
    os.environ.setdefault('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', '--no-proxy-server')
    try:
        import webview
    except ImportError:
        sys.exit('The desktop app needs pywebview: pip install "antenati[desktop]"')

    from antenati.desktop.controller import Controller
    from antenati.desktop.server import serve

    controller = Controller()
    server = serve(controller)
    window = webview.create_window('Antenati', server.url, width=1360, height=860, min_size=(980, 640))
    assert window is not None

    def pick(kind: webview.FileDialog, save_filename: str = '') -> str | None:
        chosen = window.create_file_dialog(kind, save_filename=save_filename)
        return (chosen if isinstance(chosen, str) else chosen[0]) if chosen else None

    controller.pick_folder = lambda: pick(webview.FileDialog.FOLDER)
    controller.pick_file = lambda name: pick(webview.FileDialog.SAVE, save_filename=name)
    webview.start()
    controller.close()
    server.shutdown()
