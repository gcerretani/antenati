# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Surname comparison for historical Italian spellings. Pure functions, no model involved."""

from __future__ import annotations

import random
import re
import unicodedata


def norm(s: str | None) -> str:
    """Lower case, no accents, spaces, apostrophes or punctuation: "D'Àngelo" -> "dangelo"."""
    if not s:
        return ''
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z]', '', s.lower())


def phon(s: str | None) -> str:
    """Phonetic key for historical Italian spellings: Luj = Lui, Feretti = Ferretti, Volpi = Volpe, Rofsi (long s) = Rossi."""
    s = norm(s)
    for a, b in (('fs', 's'), ('ph', 'f'), ('y', 'i'), ('j', 'i'), ('k', 'c'), ('ch', 'c'), ('gh', 'g'), ('h', ''), ('x', 's'), ('tz', 'z')):
        s = s.replace(a, b)
    s = re.sub(r'(.)\1+', r'\1', s)  # double letters -> single
    return re.sub(r'[aeiou]+$', '', s)  # the final vowel varies


def _edits_le1(a: str, b: str) -> bool:
    """True if a and b differ by at most one substitution, insertion or deletion."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i + (len(a) == len(b)) :] == b[i + 1 :]


def phon_match(query: str, cand: str, tolerant: bool = True) -> bool:
    """Same phonetic key; with `tolerant`, also one difference in the key when the wanted surname has at least 6 letters
    and the same initial (Farretti~Ferretti). Close surnames of other families remain a risk."""
    a, b = phon(query), phon(cand)
    if not a or not b:
        return False
    if a == b:
        return True
    return tolerant and len(norm(query)) >= 6 and a[0] == b[0] and _edits_le1(a, b)


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def near_surname(query: str, cand: str) -> bool:
    """Close, but not enough to confirm: one letter of difference in the phonetic key, even the initial (Zanni~Lanni);
    two if the key is long and the initial is the same (Bernardini~Barnordini)."""
    a, b = phon(query), phon(cand)
    if min(len(a), len(b)) < 3:
        return False
    d = _distance(a, b)
    return d <= 1 or (d == 2 and min(len(a), len(b)) >= 6 and a[0] == b[0])


def same_surname(query: str, text: str, tolerant: bool = True) -> str | None:
    """First word (or pair of adjacent words) of `text` that phonetically matches `query`."""
    if not phon(query):
        return None
    words = re.findall(r"[A-Za-zÀ-ÿ']+", text or '')
    for i, w in enumerate(words):
        for cand in (w, w + (words[i + 1] if i + 1 < len(words) else '')):
            if len(norm(cand)) < 3:
                continue
            if phon_match(query, cand, False):
                return cand
            # tolerance only for capitalised words: a common noun is not a surname
            if tolerant and cand[0].isupper() and phon_match(query, cand, True):
                return cand
    return None


# Readers sometimes swap surname and given name. These given names sound like common surnames (Giovanni~Giovani,
# Martino~Martini), so where a surname is expected they prove nothing, unless they are spelled exactly as the wanted one.
GIVEN_NAMES = frozenset(
    [
        'agostino',
        'alessandro',
        'andrea',
        'angela',
        'angelo',
        'angiolo',
        'anna',
        'antonia',
        'antonio',
        'bartolomeo',
        'benedetto',
        'bernardo',
        'carlo',
        'caterina',
        'cristofano',
        'domenica',
        'domenico',
        'donato',
        'fabiano',
        'ferdinando',
        'filippo',
        'francesca',
        'francesco',
        'franco',
        'gaspero',
        'giacomo',
        'giovanna',
        'giovanni',
        'girolamo',
        'giulio',
        'giuseppe',
        'gregorio',
        'guido',
        'jacopo',
        'leonardo',
        'leopoldo',
        'lorenzo',
        'luca',
        'luigi',
        'marco',
        'maria',
        'mariano',
        'martino',
        'matteo',
        'michele',
        'niccola',
        'niccolo',
        'nicola',
        'orazio',
        'orlando',
        'paolo',
        'pasquale',
        'pellegrino',
        'pietro',
        'raffaello',
        'rosa',
        'santi',
        'sebastiano',
        'silvestro',
        'simone',
        'stefano',
        'tommaso',
        'ugo',
        'valentino',
        'vincenzo',
        'vittorio',
    ]
)


# Common Tuscan surnames mixed with the wanted ones: asked for a single surname, cheap models tend to "see" it everywhere.
DECOYS = (
    'Bianchi',
    'Martini',
    'Pieri',
    'Nannetti',
    'Guerrini',
    'Fabbri',
    'Lorenzini',
    'Vannuccini',
    'Burroni',
    'Landi',
    'Galassi',
    'Sestini',
    'Mazzuoli',
    'Tiezzi',
)


def with_decoys(surnames: list[str], seed: str, total: int = 15) -> list[str]:
    """Pad to `total` surnames with decoys unlike the wanted ones, in a different order for each page."""
    extra = [d for d in DECOYS if not any(same_surname(s, d) or near_surname(s, d) for s in surnames)]
    out = list(surnames) + extra[: max(0, total - len(surnames))]
    random.Random(seed).shuffle(out)
    return out
