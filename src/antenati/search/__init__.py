# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Search surnames in photos of handwritten Italian registers with multimodal models.

    from antenati.search import load_pages, parse_reader, search

    reader = parse_reader('openrouter')
    report = search(load_pages(folder), ['Rossi'], reader.engine(api_key, cache=private_folder), reader.recipe, max_cost=0.50)

Everything that decides the outcome is here, so the command line and the desktop app can only differ in how they show it.
"""

from .engines import Answer, Engine, EngineError, FatalEngineError
from .pages import Page, load_pages, select_pages
from .pipeline import CANCELLED, CONFIRMED, QUOTA, SIMILAR, SPENDING_LIMIT, TO_CHECK, Finding, PageResult, Report, clean_surnames, locate, search
from .recipes import DEFAULT_SERVICE, SERVICE_NAMES, Reader, Recipe, parse_reader

__all__ = [
    'CANCELLED',
    'CONFIRMED',
    'DEFAULT_SERVICE',
    'QUOTA',
    'SERVICE_NAMES',
    'SIMILAR',
    'SPENDING_LIMIT',
    'TO_CHECK',
    'Answer',
    'Engine',
    'EngineError',
    'FatalEngineError',
    'Finding',
    'Page',
    'PageResult',
    'Reader',
    'Recipe',
    'Report',
    'clean_surnames',
    'load_pages',
    'locate',
    'parse_reader',
    'search',
    'select_pages',
]
