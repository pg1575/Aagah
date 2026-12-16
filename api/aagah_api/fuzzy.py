"""Forgiving search for misspelt and differently transliterated Indian place names.

Used only when the exact (FTS5 prefix) search finds too little. Every name gets a 'sound key' that folds the usual
ways one Indian name is written in Latin script (aa/a, ee/i, oo/u, w/v, z/j, ph/f, sh/s, dropped h after a
consonant, doubled letters, a final a/h), and Devanagari is transliterated to the same key. A query matches keys that
start the same way or are one or two edits away. Results are marked `fuzzy` so the app can say "Did you mean".
"""
from __future__ import annotations

import bisect
import re
import threading
from functools import lru_cache

from . import geo

_DEV_V = {'अ': 'a', 'आ': 'a', 'इ': 'i', 'ई': 'i', 'उ': 'u', 'ऊ': 'u', 'ऋ': 'ri', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au'}
_DEV_M = {'ा': 'a', 'ि': 'i', 'ी': 'i', 'ु': 'u', 'ू': 'u', 'ृ': 'ri', 'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au',
          'ं': 'n', 'ँ': 'n', 'ः': 'h', '्': ''}
_DEV_C = dict(zip('कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ',
                  ['k', 'kh', 'g', 'gh', 'n', 'ch', 'chh', 'j', 'jh', 'n', 't', 'th', 'd', 'dh', 'n', 't', 'th', 'd', 'dh',
                   'n', 'p', 'ph', 'b', 'bh', 'm', 'y', 'r', 'l', 'v', 'sh', 'sh', 's', 'h', 'l']))


def devanagari_to_latin(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch in _DEV_C:
            out.append(_DEV_C[ch])
            nxt = s[i + 1] if i + 1 < len(s) else ''
            if nxt not in _DEV_M and nxt != '़':
                out.append('a')                        # inherent vowel
        elif ch in _DEV_V:
            out.append(_DEV_V[ch])
        elif ch in _DEV_M:
            out.append(_DEV_M[ch])
        elif ch == '़':
            pass
        else:
            out.append(ch)
        i += 1
    return ''.join(out)


_RULES = [('aa', 'a'), ('ee', 'i'), ('ii', 'i'), ('oo', 'u'), ('uu', 'u'), ('ou', 'u'), ('ph', 'f'), ('w', 'v'),
          ('z', 'j'), ('q', 'k'), ('ck', 'k'), ('x', 'ks'), ('y', 'i'), ('sh', 's'), ('ch', 'c')]


def key(s: str) -> str:
    s = devanagari_to_latin(s.lower())
    s = re.sub(r'[^a-z]', '', s)
    for a, b in _RULES:
        s = s.replace(a, b)
    s = re.sub(r'([bcdfgjklmnprstv])h', r'\1', s)     # kh->k, dh->d, th->t, bh->b ...
    s = re.sub(r'(.)\1+', r'\1', s)                   # doubled letters
    s = re.sub(r'^h(?=[rlmnv])', '', s)               # Hrishikesh / Rishikesh
    t = re.sub(r'[ah]+$', '', s)                      # Shimla / Shimlah / Simla
    return t if len(t) >= 3 else s


# Old and other common names travellers still type -> the name in our data
ALIASES = {'bombay': 'Mumbai', 'bangalore': 'Bengaluru', 'banglore': 'Bengaluru', 'madras': 'Chennai',
           'calcutta': 'Kolkata', 'poona': 'Pune', 'mysore': 'Mysuru', 'gurgaon': 'Gurugram', 'trivandrum':
           'Thiruvananthapuram', 'cochin': 'Kochi', 'baroda': 'Vadodara', 'benares': 'Varanasi', 'banaras': 'Varanasi',
           'kashi': 'Varanasi', 'allahabad': 'Prayagraj', 'gauhati': 'Guwahati', 'mangalore': 'Mangaluru',
           'belgaum': 'Belagavi', 'hubli': 'Hubballi', 'calicut': 'Kozhikode', 'trichy': 'Tiruchirappalli',
           'vizag': 'Visakhapatnam', 'cawnpore': 'Kanpur', 'pondy': 'Pondicherry', 'puducherry': 'Pondicherry',
           'ooty': 'Ooty', 'udhagamandalam': 'Ooty', 'simla': 'Shimla', 'darjeeling': 'Darjiling',
           'dharamsala': 'Dharamshala', 'mcleodganj': 'McLeod Ganj', 'kodaikanal': 'Kodaikanal', 'goa': 'Goa'}


def _edits_within(a: str, b: str, k: int) -> bool:
    """Is the edit distance between a and b at most k (banded, early exit)?"""
    if abs(len(a) - len(b)) > k:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        lo = max(1, i - k)
        hi = min(len(b), i + k)
        if lo > 1:
            cur[lo - 1] = k + 1
        for j in range(lo, hi + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != b[j - 1]))
        if hi < len(b):
            cur[hi + 1:] = [k + 1] * (len(b) - hi)
        if min(cur[max(0, lo - 1):hi + 1]) > k:
            return False
        prev = cur
    return prev[-1] <= k


_lock = threading.Lock()


@lru_cache(maxsize=1)
def _index() -> tuple[list[str], list[tuple]]:
    """Sorted sound keys and their rows; built once (a second or two) on first use."""
    with _lock:
        rows = geo.db().execute('SELECT label, sub, kind, ref, weight FROM search').fetchall()
        items = sorted(((key(r[0]), r[0], r[1], r[2], r[3], float(r[4] or 0)) for r in rows), key=lambda x: x[0])
        items = [x for x in items if x[0]]
        return [x[0] for x in items], [x[1:] for x in items]


def _alias(q: str) -> str | None:
    k = key(q)
    for a, canon in ALIASES.items():
        ka = key(a)
        if k == ka or (len(k) >= 5 and _edits_within(k, ka, 1)):
            return canon
    return None


def same_sound(q: str, min_weight: float = 20) -> list[dict]:
    """Well-known places (districts, destinations) whose name sounds the same as q, or that q is an old name for."""
    keys, rows = _index()
    out = []
    for k in {key(q), key(_alias(q) or '')} - {''}:
        i = bisect.bisect_left(keys, k)
        while i < len(keys) and keys[i] == k:
            label, sub, kind, ref, w = rows[i]
            if w >= min_weight:
                out.append((-w, {'kind': kind, 'label': label, 'sub': sub,
                                 'ref': f'{ref}|{label}' if kind == 'town' else ref, 'fuzzy': True}))
            i += 1
    return [x[1] for x in sorted(out, key=lambda x: x[0])]


def search(q: str, limit: int = 10, exclude: set | None = None) -> list[dict]:
    canon = _alias(q)
    k = key(canon or q)
    if len(k) < 3:
        return []
    keys, rows = _index()
    found: dict[tuple, tuple[int, float, tuple]] = {}
    # 1. the same sound key, then keys that start the same way (still typing, or the end is wrong)
    i = bisect.bisect_left(keys, k)
    while i < len(keys) and keys[i].startswith(k) and len(found) < 300:
        found[(rows[i][0].lower(), rows[i][1])] = (0 if keys[i] == k else 1, -rows[i][4], rows[i])
        i += 1
    # 2. one or two edits away, among keys with the same first letter and a similar length
    maxd = 1 if len(k) <= 5 else 2
    lo, hi = bisect.bisect_left(keys, k[0]), bisect.bisect_left(keys, chr(ord(k[0]) + 1))
    for j in range(lo, hi):
        kk = keys[j]
        if abs(len(kk) - len(k)) <= maxd and _edits_within(k, kk, maxd):
            sig = (rows[j][0].lower(), rows[j][1])
            if sig not in found:
                found[sig] = (2, -rows[j][4], rows[j])
    out = []
    for _, _, (label, sub, kind, ref, _w) in sorted(found.values(), key=lambda x: (x[0], x[1])):
        if exclude and (label.lower(), sub) in exclude:
            continue
        out.append({'kind': kind, 'label': label, 'sub': sub,
                    'ref': f'{ref}|{label}' if kind == 'town' else ref, 'fuzzy': True})
        if len(out) >= limit:
            break
    return out
