"""Place photos from Wikimedia Commons, shown only with a verified free licence and full credit.

Where the photos come from: each place's Wikidata "image" (P18) names a file on Wikimedia Commons. Before a photo
is shown, its licence is read from the Commons API (extmetadata) and kept in `image_meta`. A photo is shown only
when the licence is public domain, CC0, CC BY or CC BY-SA, and the file carries no extra restrictions. Every photo
is shown with its author, licence and a link to its Commons page. No other image source is used; nothing is
scraped from search engines.

The licence manifest (every photo shown, with its licence) is at /api/images/manifest and can be written to a file
with `python -m aagah_api.images --manifest`.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import html
import json
import logging
import re
import sys

import httpx
from fastapi import APIRouter, Query
from sqlalchemy import Boolean, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column

from . import db, geo
from .live import http

log = logging.getLogger('aagah.images')
router = APIRouter(prefix='/api')
API = 'https://commons.wikimedia.org/w/api.php'
WIDTH = 960
RECHECK_AFTER = dt.timedelta(days=30)     # licences can change on Commons; look again monthly


class ImageMeta(db.Base):
    __tablename__ = 'image_meta'
    file: Mapped[str] = mapped_column(String(300), primary_key=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=False)          # shown only when True
    reason: Mapped[str] = mapped_column(String(200), default='')     # why not shown, or 'lookup failed'
    licence: Mapped[str] = mapped_column(String(80), default='')
    licence_url: Mapped[str] = mapped_column(String(300), default='')
    artist: Mapped[str] = mapped_column(Text, default='')
    credit: Mapped[str] = mapped_column(Text, default='')
    page_url: Mapped[str] = mapped_column(String(400), default='')
    thumb_url: Mapped[str] = mapped_column(String(600), default='')
    width: Mapped[int | None] = mapped_column()
    height: Mapped[int | None] = mapped_column()
    checked: Mapped[dt.datetime] = mapped_column(db.UTCDateTime(), default=db.now)


_FREE = re.compile(r'^(cc0|public domain|pd\b|pd-|cc by(-sa)? \d(\.\d)?( [a-z]{2,})?$|cc by(-sa)?$)', re.I)


def is_free(short: str) -> bool:
    """Public domain, CC0, CC BY and CC BY-SA in any version. Never NC (non-commercial) or ND (no derivatives)."""
    s = (short or '').strip()
    if not s or re.search(r'\b(nc|nd)\b', s, re.I) or 'non-commercial' in s.lower():
        return False
    return bool(_FREE.match(s))


def _plain(value: str) -> str:
    """Commons gives author and credit as HTML; keep the text only."""
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', value or ''))).strip()[:300]


def clean_artist(text: str) -> str:
    """Commons author fields are free text. Keep the names: drop talk links, file names and boilerplate."""
    t = _plain(text)
    m = re.match(r'No machine-readable author provided\.\s*(.+?)\s+assumed', t, re.I)
    if m:
        t = m.group(1)
    t = re.sub(r'\(\s*talk\s*\)', '', t, flags=re.I)
    t = re.sub(r'^[^:]*\.(jpe?g|png|tiff?|webp|gif|svg)\s*:\s*', '', t, flags=re.I)   # "File_name.jpg : Author"
    t = re.sub(r'\s*;\s*', '; ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ;,.')
    return t[:120] or 'Unknown author'


def judge(file: str, info: dict | None) -> dict:
    """Turn one Commons imageinfo record into what we store. Pure: easy to test."""
    if not info:
        return {'file': file, 'ok': False, 'reason': 'Not found on Commons'}
    meta = info.get('extmetadata') or {}
    get = lambda k: (meta.get(k) or {}).get('value', '')  # noqa: E731
    short = _plain(get('LicenseShortName'))
    restrictions = _plain(get('Restrictions'))
    out = {'file': file, 'licence': short, 'licence_url': get('LicenseUrl') or '',
           'artist': clean_artist(get('Artist')), 'credit': _plain(get('Credit')),
           'page_url': info.get('descriptionurl', ''), 'thumb_url': info.get('thumburl') or '',
           'width': info.get('thumbwidth'), 'height': info.get('thumbheight')}
    if not is_free(short):
        return {**out, 'ok': False, 'reason': f'Licence not on the allowed list: {short or "none given"}'}
    if restrictions:
        return {**out, 'ok': False, 'reason': f'Extra restrictions: {restrictions[:120]}'}
    if not out['thumb_url'] or not out['page_url']:
        return {**out, 'ok': False, 'reason': 'No image address returned'}
    return {**out, 'ok': True, 'reason': ''}


async def lookup(files: list[str]) -> dict[str, dict]:
    """Ask Commons about up to 50 files in one request. Returns {} on any failure (nothing is cached then)."""
    files = [f for f in dict.fromkeys(files) if f][:50]
    if not files:
        return {}
    params = {'action': 'query', 'format': 'json', 'formatversion': '2', 'prop': 'imageinfo', 'maxlag': '5',
              'iiprop': 'url|extmetadata', 'iiurlwidth': str(WIDTH),
              'iiextmetadatafilter': 'LicenseShortName|LicenseUrl|Artist|Credit|Restrictions',
              'titles': '|'.join(f'File:{f}' for f in files)}
    try:
        r = await http().get(API, params=params, timeout=20)
        r.raise_for_status()
        pages = r.json()['query']['pages']
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.info('Commons lookup failed: %r', e)
        return {}
    by_norm = {f.replace('_', ' '): f for f in files}
    out = {}
    for p in pages:
        name = p.get('title', '').removeprefix('File:')
        file = by_norm.get(name.replace('_', ' '), name)
        out[file] = judge(file, (p.get('imageinfo') or [None])[0] if not p.get('missing') else None)
    return out


def _row_json(m: dict) -> dict:
    return {'file': m['file'], 'thumb_url': m['thumb_url'], 'width': m['width'], 'height': m['height'],
            'artist': clean_artist(m['artist']), 'licence': m['licence'], 'licence_url': m['licence_url'], 'page_url': m['page_url'],
            'credit_line': f"Photo: {clean_artist(m['artist'])}, {m['licence']}, via Wikimedia Commons"}


_COLS = ('file', 'ok', 'reason', 'licence', 'licence_url', 'artist', 'credit', 'page_url', 'thumb_url', 'width', 'height')


async def images_for(files: list[str]) -> dict[str, dict | None]:
    """Verified photo for each file, or None. Looks up what is missing or stale, in batches of 50.
    A lookup that fails (network, rate limit) stores nothing, so it is simply tried again next time."""
    files = [f for f in dict.fromkeys(files) if f]
    now = db.now()
    known: dict[str, dict] = {}
    with db.session() as s:
        for m in s.scalars(select(ImageMeta).where(ImageMeta.file.in_(files))):
            if now - m.checked < RECHECK_AFTER:
                known[m.file] = {k: getattr(m, k) for k in _COLS}
    todo = [f for f in files if f not in known]
    for i in range(0, len(todo), 50):
        got = await lookup(todo[i:i + 50])
        if not got:
            continue
        with db.session() as s:
            for f in todo[i:i + 50]:
                d = got.get(f)
                if d is None:
                    continue
                row = s.get(ImageMeta, f) or ImageMeta(file=f)
                for k in _COLS:
                    if k in d:
                        setattr(row, k, d[k])
                row.checked = now
                s.add(row)
                known[f] = {k: d.get(k, getattr(row, k)) for k in _COLS}
    return {f: (_row_json(known[f]) if f in known and known[f]['ok'] else None) for f in files}


@router.get('/images')
async def place_images(ids: str = Query(max_length=1200)):
    """Photos for places by Wikidata id (comma-separated, up to 60)."""
    qids = [q for q in ids.split(',') if re.fullmatch(r'Q\d{1,12}', q)][:60]
    files = {}
    for q in qids:
        p = geo.place(q)
        if p and p.get('image'):
            files[q] = p['image']
    got = await images_for(list(files.values())) if files else {}
    return {'images': {q: got.get(f) for q, f in files.items()},
            'note': 'Photos from Wikimedia Commons, shown only with a free licence (public domain, CC0, CC BY, CC BY-SA).'}


@router.get('/images/manifest')
def manifest():
    """Every photo Aagah has checked: the ones it shows with their licence, and the ones it refused and why."""
    with db.session() as s:
        rows = list(s.scalars(select(ImageMeta).order_by(ImageMeta.file)))
        shown = [{**_row_json({k: getattr(m, k) for k in _COLS}), 'checked': m.checked.isoformat()} for m in rows if m.ok]
        refused = [{'file': m.file, 'reason': m.reason, 'licence': m.licence} for m in rows if not m.ok]
    return {'shown': shown, 'refused': refused, 'source': 'Wikimedia Commons', 'api': API,
            'rule': 'public domain, CC0, CC BY, CC BY-SA; no NC/ND; no extra restrictions; author and licence shown'}


if __name__ == '__main__' and '--manifest' in sys.argv:
    db.init_db()
    print(json.dumps(manifest(), indent=1, ensure_ascii=False))
    asyncio.run(asyncio.sleep(0))
