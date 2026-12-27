# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns the model's blind transcription into records, and looks for the wanted surnames in them."""

from __future__ import annotations

from .names import GIVEN_NAMES, near_surname, norm, phon, same_surname


def _clean(s: str) -> str | None:
    s = s.strip()
    return None if s in ('', '?', '-') else s


def parse_line(line: str) -> dict:
    """ "7 | 3 maggio | nascita | nato: Rossi, Anna; padre: ?, Luigi" -> record with number, date, event and persons."""
    parts = str(line).split('|', 3)
    parts = [''] * (4 - len(parts)) + parts  # if fields are missing, persons are still the last one
    persons = []
    for chunk in parts[3].split(';'):
        role, sep, name = chunk.partition(':')
        if not sep:
            role, name = '', chunk
        surname, _, given = name.partition(',')
        if _clean(surname) or _clean(given):
            persons.append({'surname': _clean(surname), 'given': _clean(given), 'role': _clean(role)})
    return {'number': _clean(parts[0]), 'date': _clean(parts[1]), 'event': _clean(parts[2]), 'persons': persons}


def _name(p: dict) -> str:
    return ' '.join(str(x) for x in (p.get('given'), p.get('surname')) if x)


def _is(query: str, person: dict, tolerant: bool = True) -> bool:
    surname, given = str(person.get('surname') or ''), str(person.get('given') or '')
    words = surname.split()
    if norm(query) == norm(surname) or (len(words) > 1 and phon(query) == phon(surname)):
        return True
    text = ' '.join(w for w in words if norm(w) == norm(query) or norm(w) not in GIVEN_NAMES)
    if same_surname(query, text[:1].upper() + text[1:], tolerant):
        return True
    # the surname may end up in the given name; only the exact spelling counts there, or "Rosa" would pass for Rossi
    return norm(query) in {norm(w) for w in given.split()}


def _select(records: list[dict], test) -> list[dict]:
    out = []
    for r in records:
        persons = [p for p in r.get('persons') or [] if isinstance(p, dict)]
        for p in persons:
            if test(p):
                found = {
                    'person': _name(p),
                    'role': p.get('role'),
                    'number': r.get('number'),
                    'date': r.get('date'),
                    'event': r.get('event'),
                    'others': [f'{_name(o)} ({o.get("role") or "?"})' for o in persons if o is not p and _name(o)],
                }
                if found not in out:  # bands overlap: the same record may be read twice
                    out.append(found)
    return out


def match(records: list[dict], query: str, tolerant: bool = True) -> list[dict]:
    """Records where a person bears the wanted surname, with role and the other people named.

    Without `tolerant` only the spellings that sound the same count (Rofsi = Rossi); with it, also those one letter away
    (Farretti~Ferretti, but also another family): they are worth showing, not a confirmation."""
    return _select(records, lambda p: _is(query, p, tolerant))


def near(records: list[dict], query: str) -> list[dict]:
    """Readings a letter away from the wanted surname: they confirm nothing, but tell the user where to look."""
    return _select(records, lambda p: not _is(query, p) and near_surname(query, str(p.get('surname') or '')))


def by_act(records: list[dict]) -> list[dict]:
    """Records of the same act together: `match` returns one for each person who bears the surname."""

    def named(r: dict) -> str:
        return f'{r.get("person")} ({r.get("role") or "?"})'

    acts: dict[tuple, dict] = {}
    for r in records:
        others = list(r.get('others') or [])
        key = (r.get('number'), r.get('date'), r.get('event'), *sorted([named(r), *others]))
        act = acts.setdefault(key, {'event': r.get('event'), 'date': r.get('date'), 'number': r.get('number'), 'people': [], 'others': others})
        act['people'].append({'name': r.get('person'), 'role': r.get('role')})
        if named(r) in act['others']:
            act['others'].remove(named(r))
    return list(acts.values())
