# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""PyInstaller recipe: one folder with the desktop app and the command line, that share everything else.

Run it from the root of the repository, where antenati is installed: pyinstaller --noconfirm packaging/antenati.spec
A folder starts much faster than a single file, which unpacks itself every time and is often mistaken for malware.
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

from antenati import __version__

ROOT = Path(SPECPATH).parent
ICONS = ROOT / 'packaging' / 'icons'
ICON = str(ICONS / {'win32': 'antenati.ico', 'darwin': 'antenati.icns'}.get(sys.platform, 'antenati.png'))
# On Windows and macOS "Antenati" and "antenati" would be the same file.
APP, COMMAND = 'AntenatiApp', 'antenati'

shared = {
    'datas': [*collect_data_files('antenati.desktop'), *copy_metadata('keyring')],
    # Loaded by name while running, so that PyInstaller cannot see them (see #90 for the first).
    'hiddenimports': ['text_unidecode', *collect_submodules('keyring.backends')],
    'excludes': ['tkinter', 'pytest'],
}
app = Analysis([str(ROOT / 'src/antenati/desktop/__main__.py')], **shared)
command = Analysis([str(ROOT / 'src/antenati/__main__.py')], **shared)

if sys.platform.startswith('linux'):
    # The graphics drivers of the user's system need its own version of these, which may be newer than ours.
    of_the_system = ('libstdc++.so.', 'libgcc_s.so.', 'libgbm.so.')
    for analysis in (app, command):
        analysis.binaries = [b for b in analysis.binaries if not Path(b[0]).name.startswith(of_the_system)]

common = {'exclude_binaries': True, 'icon': ICON, 'upx': False}
app_exe = EXE(PYZ(app.pure), app.scripts, name=APP, console=False, **common)
command_exe = EXE(PYZ(command.pure), command.scripts, name=COMMAND, console=True, **common)
folder = COLLECT(app_exe, app.binaries, app.datas, command_exe, command.binaries, command.datas, name='antenati', upx=False)

if sys.platform == 'darwin':
    BUNDLE(
        folder,
        name='Antenati.app',
        icon=ICON,
        bundle_identifier='io.github.gcerretani.antenati',
        version=__version__,
        info_plist={
            'CFBundleExecutable': APP,
            'CFBundleShortVersionString': __version__.split('+')[0],
            'LSMinimumSystemVersion': '13.0',  # the first with Safari 16, that draws the window
            'NSHighResolutionCapable': True,
            'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
        },
    )
