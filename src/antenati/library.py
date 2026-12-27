# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""What antenati remembers of each register: where it is, what was found in it, and what the user or an agent decided.

It is kept in the private data folder of the user, one file for each register, and never next to the images, which may be
shared: results contain transcriptions. The command line and the desktop app read and write the same files.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from slugify import slugify

from antenati.errors import InputError
from antenati.filesystem import atomic_replace, read_shared_text, user_data_dir

logger = logging.getLogger(__name__)

VERSION = 1
MARKS = ('yes', 'no', 'later')
AUTHORS = ('user', 'agent')
LOCK_TIMEOUT = 10  # seconds
LOCK_STALE = 30  # left behind by a program that was killed
_RANK = {'confirmed': 2, 'similar': 1, 'to_check': 0}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def register_id(folder: Path) -> str:
    return sha256(os.path.normcase(folder.resolve()).encode()).hexdigest()[:20]


def _file(folder: Path) -> Path:
    return user_data_dir() / 'registers' / f'{register_id(folder)}.json'


def folder_of(register: str) -> Path:
    """The folder of a register in the list, by its ID."""
    if re.fullmatch('[0-9a-f]{20}', register) and (data := _read(user_data_dir() / 'registers' / f'{register}.json')):
        return Path(data['folder'])
    raise InputError('unknown_register', 'this register is not in the list')


def finding_id(filename: str, surname: str) -> str:
    """``pag-06:puccinelli``: the same after every search, so that it can be written down."""
    return f'{filename.removesuffix(".jpg")}:{slugify(surname)}'


def _read(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(read_shared_text(path))
    except FileNotFoundError:
        return None
    except ValueError as e:
        raise OSError(f'{path} is damaged: delete it, or restore it from a copy') from e
    if not isinstance(data, dict) or data.get('version') != VERSION:
        raise OSError(f'{path} was written by another version of antenati')
    return data


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Commands may run in parallel, above all when an agent launches them: none may lose what another writes."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = path.with_suffix('.lock')
    deadline = time.monotonic() + LOCK_TIMEOUT
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):  # Windows denies access to a file about to disappear
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() > deadline:
                raise OSError(f'{path} is in use by another antenati') from None
            time.sleep(0.02)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


@contextmanager
def _edit(folder: Path) -> Iterator[dict[str, Any]]:
    path = _file(folder)
    _follow(folder)
    with _locked(path):
        data = _read(path) or {'version': VERSION, 'folder': str(folder.resolve()), 'added': _now(), 'surnames': {}, 'readings': {}, 'marks': {}}
        if folder.is_dir():  # what is still needed to show and recognise the register if the folder disappears
            data['known_as'] = _identity(folder)
        yield data
        _write(path, data)


def _write(path: Path, data: dict[str, Any]) -> None:
    temporary = path.with_suffix(f'.{os.getpid()}-{threading.get_ident()}')
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    atomic_replace(temporary, path)


def _identity(folder: Path) -> dict[str, Any]:
    from antenati import provenance

    source = None
    with suppress(OSError, ValueError):
        source = (provenance.read_index(folder) or {}).get('manifest_url')
    return {**_describe(folder), 'source': source}


def _follow(folder: Path) -> None:
    """If `folder` is new but holds a register whose own folder disappeared, it was moved: keep what was known of it."""
    if _file(folder).exists() or not folder.is_dir() or not (source := _identity(folder)['source']):
        return
    for path, data in _all():
        if (data.get('known_as') or {}).get('source') == source and not Path(data['folder']).is_dir():
            with suppress(InputError):  # another program may be doing the same
                relocate(path.stem, folder)
            return


def remember(folder: Path) -> None:
    """Add a register to the list, or put it back there."""
    with _edit(folder) as data:
        data.pop('hidden', None)


def forget(register: str, *, delete_results: bool = False) -> None:
    """Take a register off the list. The images stay where they are.

    What was found is kept, and comes back if the folder is added again, unless `delete_results`."""
    path = user_data_dir() / 'registers' / f'{register}.json'
    folder_of(register)
    with _locked(path):
        if delete_results:
            path.unlink(missing_ok=True)
        elif data := _read(path):
            data['hidden'] = True
            _write(path, data)


def relocate(register: str, folder: Path) -> str:
    """Tell where the folder of a register is now, and return its new ID. Results and marks follow it."""
    from antenati.search.pages import load_pages

    old, new = user_data_dir() / 'registers' / f'{register}.json', _file(folder)
    folder_of(register)
    names = {p.path.name: p.canvas_id for p in load_pages(folder)} if folder.is_dir() else {}
    if not names:
        raise InputError('no_images', f'There are no images in {folder}.')
    if old == new:
        return register
    with _locked(min(old, new)), _locked(max(old, new)):
        if (data := _read(old)) is None:
            raise InputError('unknown_register', 'this register is not in the list')
        known, identity = data.get('known_as') or {}, _identity(folder)
        files = {file for pages in data['readings'].values() for file in pages}
        addresses = {(Path(f['path']).name, f['url']) for p in data['readings'].values() for o in p.values() for f in o.values() if f and f.get('url')}
        if (
            (known.get('source') and identity['source'] and known['source'] != identity['source'])
            or (files and not files & names.keys())
            or any(names.get(name) not in (None, url) for name, url in addresses)
        ):
            raise InputError('other_register', f'{folder} holds another register')
        if there := _read(new):
            data = _merged(data, there)
        data.update(folder=str(folder.resolve()), known_as=identity)
        data.pop('hidden', None)
        _write(new, data)
        old.unlink()
    return new.stem


def _merged(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """The same register was used in two places: nothing found or decided in either is lost."""
    readings = {r: {file: dict(outcome) for file, outcome in pages.items()} for r, pages in old['readings'].items()}
    for reader, pages in new['readings'].items():
        for file, outcome in pages.items():
            mine = readings.setdefault(reader, {}).setdefault(file, {})
            for key, finding in outcome.items():
                mine[key] = _newer(mine.get(key), finding) or mine.get(key)
    marks = {i: dict(m) for i, m in old['marks'].items()}
    for i, given in new['marks'].items():
        for author, mark in given.items():
            if author not in marks.setdefault(i, {}) or mark['at'] >= marks[i][author]['at']:
                marks[i][author] = mark
    searched = max(old.get('searched') or '', new.get('searched') or '')
    return {
        **new,
        'added': min(old['added'], new['added']),
        **({'searched': searched} if searched else {}),
        'surnames': {**old['surnames'], **new['surnames']},
        'readings': readings,
        'marks': marks,
    }


def try_remember(folder: Path) -> None:
    """A download that went well must not fail because of this list."""
    try:
        remember(folder)
    except OSError as e:
        logger.warning('Cannot add %s to the list of registers: %s', folder, e)


def save_search(folder: Path, reader: str, surnames: list[str], findings: list[dict[str, Any]], read: list[str]) -> None:
    """Keep the outcome of a search. `read` lists the files that were read: there, a surname without findings was not seen.

    Each reader has its own outcome: what Claude missed does not cancel what OpenRouter found."""
    found = {(Path(f['path']).name, slugify(f['surname'])): {k: v for k, v in f.items() if k != 'marks'} for f in findings}
    with _edit(folder) as data:
        data.pop('hidden', None)
        data['searched'] = _now()
        pages = data['readings'].setdefault(reader, {})
        for surname in surnames:
            key = slugify(surname)
            data['surnames'].setdefault(key, surname)
            for file in {*read, *(name for name, s in found if s == key)}:
                outcome = pages.setdefault(file, {})
                outcome[key] = _newer(outcome.get(key), found.get((file, key)))


def _newer(old: dict[str, Any] | None, new: dict[str, Any] | None) -> dict[str, Any] | None:
    """The outcome to keep after the same reader searched again, perhaps with a quick search or without locating."""
    if not old or not new:
        return new
    if old.get('reread') and not new.get('reread'):
        return old
    return {**new, 'places': new.get('places') or old.get('places') or []}


def save_places(folder: Path, reader: str, file: str, places: dict[str, list[list[float]]]) -> None:
    """Add where the surnames are written to what `reader` found on a page."""
    with _edit(folder) as data:
        outcome = data['readings'].get(reader, {}).get(file, {})
        for surname, boxes in places.items():
            if boxes and (finding := outcome.get(slugify(surname))):
                finding['places'] = boxes


def _load(folder: Path) -> dict[str, Any]:
    _follow(folder)
    if (data := _read(_file(folder))) is None:
        raise InputError('unknown_register', f'antenati knows nothing about {folder}', 'Search it first: antenati search FOLDER SURNAME')
    return data


def _findings(data: dict[str, Any], numbers: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """One for each page and surname: the strongest outcome, whoever read it."""
    numbers = numbers or {}
    best: dict[str, dict[str, Any]] = {}
    for reader, pages in data['readings'].items():
        for file, outcome in pages.items():
            for key, finding in outcome.items():
                if finding is None:
                    continue
                name = finding_id(file, key)
                old = best.get(name)
                readers = [*(old['read_by'] if old else []), reader]
                if old is None or _RANK[finding['status']] > _RANK[old['status']]:
                    best[name] = {**finding, 'places': finding.get('places') or (old or {}).get('places', [])}
                elif not old['places']:  # whoever saw it more surely may not have pointed at it
                    old['places'] = finding.get('places') or []
                best[name]['read_by'] = readers
    for name, finding in best.items():
        file = Path(finding['path']).name
        finding['path'] = str(Path(data['folder']) / file)  # the folder may have been moved after the search
        finding['page'] = numbers.get(file, finding['page'])  # it changes if more pages are downloaded later
        finding['marks'] = data['marks'].get(name, {})
    return sorted(best.values(), key=lambda f: (-_RANK[f['status']], f['maybe_blank'], f['page'], f['surname']))


def _numbers(folder: Path) -> dict[str, int]:
    from antenati.search.pages import load_pages

    try:
        return {p.path.name: p.number for p in load_pages(folder)}
    except (OSError, ValueError):
        return {}


def results(folder: Path, surnames: list[str] | None = None) -> dict[str, Any]:
    """Everything found in a register, over all its searches, or only what concerns some surnames."""
    data = _load(folder)
    if surnames:
        wanted = {slugify(s) for s in surnames}
        if missing := [s for s in surnames if slugify(s) not in data['surnames']]:
            raise InputError('never_searched', f'never searched in this register: {", ".join(missing)}', 'antenati search FOLDER SURNAME')
        data['surnames'] = {k: v for k, v in data['surnames'].items() if k in wanted}
        data['readings'] = {r: {f: {k: v for k, v in o.items() if k in wanted} for f, o in p.items()} for r, p in data['readings'].items()}
    from antenati.search.pages import page_ranges

    numbers = _numbers(folder)
    findings = _findings(data, numbers)
    read: dict[str, set[str]] = {key: set() for key in data['surnames']}
    for pages in data['readings'].values():
        for file, outcome in pages.items():
            for key in outcome:
                read[key].add(file)
    seen = {slugify(f['surname']) for f in findings}
    return {
        'searched': data.get('searched'),
        'pages_read': {data['surnames'][key]: page_ranges(numbers[f] for f in files if f in numbers) for key, files in read.items()},
        'never_seen': [data['surnames'][key] for key, files in read.items() if files and key not in seen],
        'findings': findings,
    }


def marks(folder: Path) -> dict[str, Any]:
    """Every mark in a register, by result ID."""
    return (_read(_file(folder)) or {'marks': {}})['marks']


def already_read(folder: Path, reader: str, surnames: list[str], *, quick: bool = False) -> set[str]:
    """Files that `reader` has already searched for all of `surnames`: their answers are normally still saved.

    Unless the search is `quick`, a page flagged but never read again does not count."""
    _follow(folder)
    pages = (_read(_file(folder)) or {'readings': {}})['readings'].get(reader, {})

    def done(outcome: dict[str, Any], key: str) -> bool:
        return key in outcome and (quick or outcome[key] is None or bool(outcome[key].get('reread')))

    return {file for file, outcome in pages.items() if all(done(outcome, slugify(s)) for s in surnames)}


def mark(folder: Path, ids: list[str], value: str | None, author: str, note: str | None = None) -> list[dict[str, Any]]:
    """Write down a decision, or remove it if `value` is None. The user and the agent never overwrite each other.

    Each result comes back with the mark it replaces, if any, as `previous`."""
    previous: dict[str, Any] = {}
    _load(folder)
    with _edit(folder) as data:
        known = {f['id'] for f in _findings(data)}
        if missing := [i for i in ids if i not in known]:
            raise InputError('unknown_id', f'no such result: {", ".join(missing)}', 'antenati results FOLDER lists them')
        for i in ids:
            marks = data['marks'].setdefault(i, {})
            previous[i] = marks.get(author)
            if value is None:
                marks.pop(author, None)
            else:
                marks[author] = {'mark': value, 'at': _now(), **({'note': note} if note else {})}
        return [{**f, 'previous': previous[f['id']]} for f in _findings(data, _numbers(folder)) if f['id'] in ids]


def _all() -> Iterator[tuple[Path, dict[str, Any]]]:
    """Every file that can be read: a damaged one must not hide the others."""
    for path in (user_data_dir() / 'registers').glob('*.json'):
        with suppress(OSError):
            if data := _read(path):
                yield path, data


def find(text: str) -> str:
    """The ID of a register in the list, from its ID or its folder, which may no longer exist."""
    register = text if re.fullmatch('[0-9a-f]{20}', text) else register_id(Path(text))
    folder_of(register)
    return register


def registers() -> list[dict[str, Any]]:
    """The registers downloaded or searched on this computer, the latest first."""
    out = []
    for path, data in _all():
        if data.get('hidden'):
            continue
        findings = _findings(data)
        folder = Path(data['folder'])
        exists = folder.is_dir()
        known = data.get('known_as') or {}
        out.append(
            {
                'id': path.stem,
                'folder': data['folder'],
                'exists': exists,
                **(_describe(folder) if exists or not known else {k: known[k] for k in ('title', 'pages')}),
                'surnames': list(data['surnames'].values()),
                **{status: sum(f['status'] == status for f in findings) for status in _RANK},
                'unmarked': sum(not f['marks'] for f in findings),
                'used': data.get('searched') or data['added'],
            }
        )
    return sorted(out, key=lambda r: r['used'], reverse=True)


def _describe(folder: Path) -> dict[str, Any]:
    from antenati import iiif, provenance
    from antenati.search.pages import load_pages

    title, pages = folder.name, 0
    # A folder of photos has no manifest, and a manifest may lack some fields: the name of the folder is enough.
    with suppress(Exception):
        manifest = json.loads((folder / provenance.MANIFEST_FILENAME).read_text(encoding='utf-8'))
        parts = [iiif.get_metadata_value(manifest, label) for label in (iiif.META_CONTEXT, iiif.META_TYPOLOGY, iiif.META_TITLE)]
        title = f'{parts[0].split(">")[-1].strip()}, {parts[1]} {parts[2]}'
    with suppress(OSError, ValueError):
        pages = len(load_pages(folder)) if folder.is_dir() else 0
    return {'title': title, 'pages': pages}
