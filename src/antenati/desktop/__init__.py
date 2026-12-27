# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop app: a local web page in a window of its own, over the same engine as the command line. See docs/architecture.md."""

from .window import main

__all__ = ['main']
