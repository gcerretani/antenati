# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Who reads the pages: services, recipes (which model does each step) and the ``SERVICE[:MODEL]`` notation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from antenati.errors import InputError

from .cli_tools import billing_variable
from .engines import SERVICES, ChatService, CommandLineTools, Engine, is_cli_model


@dataclass(frozen=True)
class Recipe:
    search: str  # looks for the surnames on every page
    search_also: str | None = None  # a second look: different models miss different names
    read: str | None = None  # transcribes the flagged pages without knowing the surnames; default: `search`
    read_bands: int = 2
    second: str | None = None  # reads again, still blind, what the first reader did not confirm
    second_bands: int = 1
    locate: str | None = None  # points at the names on the image; it never changes a result
    decoys: bool = False
    usd_per_page: float | None = None  # screening; None: unknown
    usd_per_reading: float | None = None  # reading a flagged page again
    usd_per_place: float | None = None  # finding where the names of a flagged page are written
    measured: bool = False  # this exact combination was tried on a set of annotated registers

    @property
    def reader(self) -> str:
        return self.read or self.search

    @property
    def models(self) -> list[str]:
        return self.models_for(locate=True)

    def models_for(self, *, quick: bool = False, locate: bool = False) -> list[str]:
        """The models that a search with these options really uses."""
        used = [self.search, self.search_also]
        if not quick:
            used += [self.reader, self.second, self.locate if locate else None]
        return list(dict.fromkeys(m for m in used if m))

    def usd_per_flagged_page(self, *, quick: bool = False, locate: bool = False) -> float | None:
        if quick:
            return 0.0
        if self.usd_per_reading is None or (locate and self.usd_per_place is None):
            return None
        return round(self.usd_per_reading + (self.usd_per_place or 0 if locate else 0), 6)

    @classmethod
    def single(cls, model: str) -> Recipe:
        """One model for every step."""
        return cls(search=model, locate=model, decoys=not is_cli_model(model), read_bands=1 if is_cli_model(model) else 2)


# The measured combination of each service.
RECIPES = {
    'openrouter': Recipe(
        search='google/gemini-3.1-flash-lite',
        search_also='meta/muse-ember-1.1',
        read='google/gemini-3.8-flash',
        read_bands=2,
        second='google/gemini-3.8-flash',
        second_bands=3,
        locate='google/gemini-3.8-flash',
        decoys=True,
        usd_per_page=0.0014,
        usd_per_reading=0.020,  # price of Gemini 3.8 Flash from 1 January 2027, twice the previous one
        usd_per_place=0.004,
        measured=True,
    ),
    'claude': Recipe(search='claude-cli/sonnet', locate='claude-cli/sonnet', read_bands=1, measured=True),
    'codex': Recipe(search='codex-cli/gpt-6.2-sol', locate='codex-cli/gpt-6.2-sol', read_bands=1, measured=True),
}
DEFAULT_SERVICE = 'openrouter'
KEY_VARIABLES = {'openrouter': 'OPENROUTER_API_KEY'}
RECIPIENTS = {'claude': 'Anthropic', 'codex': 'OpenAI', 'openrouter': 'openrouter.ai'}  # who receives the images
SERVICE_NAMES = ('openrouter', 'claude', 'codex', 'ollama')


@dataclass(frozen=True)
class Reader:
    """A service and what it is asked to do. Shared by every interface, so they all behave the same."""

    service: str
    recipe: Recipe

    @property
    def name(self) -> str:
        """``claude``, or ``claude:opus`` for a model chosen by the user."""
        if self.recipe == RECIPES.get(self.service):
            return self.service
        return f'{self.service}:{self.recipe.search.split("-cli/")[-1]}'

    @property
    def uses_account(self) -> bool:
        """Claude Code or Codex, signed in by the user."""
        return self.service in ('claude', 'codex')

    @property
    def local(self) -> bool:
        return self.service not in RECIPIENTS

    @property
    def recipient(self) -> str | None:
        return RECIPIENTS.get(self.service)

    @property
    def key_variable(self) -> str | None:
        """The environment variable where the API key is usually kept; None if no key is needed."""
        return KEY_VARIABLES.get(self.service)

    @property
    def billed_to(self) -> str | None:
        """The variable that makes Claude Code or Codex charge an API account instead of the subscription."""
        return billing_variable(self.service, dict(os.environ)) if self.uses_account else None

    @property
    def spending_limit(self) -> bool:
        """Whether a limit in USD means anything: a subscription has no price, and Codex never tells what it charges."""
        return self.service == 'openrouter' or (self.service == 'claude' and self.billed_to is not None)

    def engine(self, api_key: str | None = None, cache: Path | None = None, *, wait: bool = True) -> Engine:
        """Without `wait`, the search stops instead of waiting for the quota of a subscription to be renewed."""
        service = None if self.uses_account else ChatService(SERVICES[self.service], api_key)
        return Engine(service, cache=cache, tools=CommandLineTools(wait=wait))


def parse_reader(text: str) -> Reader:
    """``claude``, ``claude:opus``, ``ollama:qwen3-vl:8b``. Only the first colon separates service and model."""
    service, colon, model = text.strip().partition(':')
    service, model = service.strip().lower(), model.strip()
    if service not in SERVICE_NAMES:
        raise InputError('unknown_service', f'unknown service {service!r}: choose one of {", ".join(SERVICE_NAMES)}')
    if not model:
        if colon or service not in RECIPES:
            raise InputError('model_required', f'write the model too, as in {service}:MODEL; "antenati models {service}" lists them')
        return Reader(service, RECIPES[service])
    if model.startswith('-'):
        raise InputError('unknown_model', f'not a model name: {model!r}')
    name = f'{service}-cli/{model}' if service in ('claude', 'codex') else model
    known = RECIPES.get(service)
    # The recipe itself, when it uses just this model.
    return Reader(service, known if known and known.models == [name] else Recipe.single(name))
