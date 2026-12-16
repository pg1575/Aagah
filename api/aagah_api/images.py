"""Photos of places from Wikimedia Commons, with their licence and credit.

Each place's photo is the image on its own Wikidata item (property P18), shipped in aagah.sqlite, so a page
never shows a generic or wrong landmark. Before a photo is shown we read the file's licence from the Commons
API and keep only free licences (CC0, public domain, CC BY, CC BY-SA). The page links the photo to its Commons
file page and shows author and licence, as those licences require. Images are hotlinked from Wikimedia's
thumbnail servers (allowed by Wikimedia); nothing is copied into this repository.
"""
from __future__ import annotations

import datetime as dt
import gzip
import html
import json
import logging
import re
import time
from functools import lru_cache

import httpx
from fastapi import APIRouter, Query
from sqlalchemy import select

from . import geo, live
from .db import ImageMeta, now, session

log = logging.getLogger('aagah.images')
router = APIRouter(prefix='/api')
API = 'https://commons.wikimedia.org/w/api.php'
FREE = re.compile(r'^(cc0|pd|public domain|cc[- ]by(-sa)?[- ]?\d|cc-by|cc-by-sa)', re.I)
REFRESH_DAYS = 30
CARD_W, HERO_W = 500, 1280

STATIC = __import__('pathlib').Path(__file__).resolve().parent / 'data' / 'image_licences.json.gz'
_cool_until = 0.0          # after a 429, leave Commons alone until then


@lru_cache(maxsize=1)
def static_meta() -> dict:
    """Licences fetched at data-build time (data/build/fetch_image_licences.py), if that file is present."""
    try:
        return json.loads(gzip.decompress(STATIC.read_bytes()))
    except (OSError, ValueError):
        return {}


live.SOURCES['commons'] = live.SourceHealth('commons', 'Wikimedia Commons', 'Place photos and their licences', 30 * 86400)


def _text(v: str, n: int = 120) -> str:
    t = html.unescape(re.sub(r'<[^>]+>', ' ', v or ''))
    t = re.sub(r'\s+', ' ', t).strip()
    return t[:n] + ('…' if len(t) > n else '')


def parse(page: dict) -> dict | None:
    """Commons imageinfo -> what a page needs, or None if the file is missing or not freely licensed."""
    info = (page.get('imageinfo') or [None])[0]
    if not info or 'missing' in page:
        return None
    m = {k: (v or {}).get('value', '') for k, v in (info.get('extmetadata') or {}).items()}
    lic, short = m.get('License', ''), m.get('LicenseShortName', '')
    if m.get('NonFree') or not (FREE.match(lic) or FREE.match(short)):
        return None
    if m.get('Restrictions'):                  # personality rights, trademarks...: leave out to be safe
        return None
    thumb = (info.get('thumburl') or info.get('url') or '').split('?')[0]
    if not thumb or info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp'):
        return None
    artist = _text(m.get('Artist', '')) or 'Unknown author'
    hero = thumb       # Commons serves standard thumbnail widths; ask for the larger one only if the file is that big
    if (info.get('width') or 0) >= HERO_W and re.search(r'/\d+px-', thumb):
        hero = re.sub(r'/\d+px-', f'/{HERO_W}px-', thumb)
    return {'url': thumb, 'hero': hero, 'width': info.get('thumbwidth'), 'height': info.get('thumbheight'),
            'page': info.get('descriptionurl'), 'licence': short or lic, 'licence_url': m.get('LicenseUrl') or None,
            'artist': artist, 'credit': f'Photo: {artist}, {short or lic}, via Wikimedia Commons',
            'attribution_required': m.get('AttributionRequired', 'true') != 'false',
            'source': 'Wikimedia Commons', 'retrieved': now().isoformat()}


async def _fetch(files: list[str]) -> dict[str, dict | None]:
    global _cool_until
    out: dict[str, dict | None] = {}
    if time.time() < _cool_until:
        return out
    chunks, cur, size = [], [], 0          # keep each GET under ~6 KB: names in Indian scripts encode long
    for f in files:
        n = len(f.encode()) * 3 + 10
        if cur and (len(cur) >= 40 or size + n > 6000):
            chunks.append(cur)
            cur, size = [], 0
        cur.append(f)
        size += n
    if cur:
        chunks.append(cur)
    for chunk in chunks:
        try:
            r = await live._get('commons', API, {
                'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size|mime',
                'iiurlwidth': CARD_W, 'titles': '|'.join(f'File:{f}' for f in chunk)})
            q = r.json().get('query', {})
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:   # rate limited: back off as asked, show pages without photos meanwhile
                try:
                    wait = int(e.response.headers.get('Retry-After', '300'))
                except ValueError:
                    wait = 300
                _cool_until = time.time() + min(max(wait, 60), 3600)
            log.warning('commons failed: %s', e.response.status_code)
            break                               # not cached: try again next time
        except (httpx.HTTPError, ValueError) as e:
            log.warning('commons failed: %r', e)
            break
        norm = {x['to']: x['from'] for x in q.get('normalized', [])}
        for page in q.get('pages', {}).values():
            title = norm.get(page.get('title'), page.get('title', ''))
            out[title.removeprefix('File:')] = parse(page)
        for f in chunk:
            out.setdefault(f, None)
    return out


async def for_files(files: list[str]) -> dict[str, dict | None]:
    files = [f for f in dict.fromkeys(files) if f]
    shipped = static_meta()
    have: dict[str, dict | None] = {f: shipped[f] for f in files if f in shipped}
    files = [f for f in files if f not in have]
    fresh_after = now() - dt.timedelta(days=REFRESH_DAYS)
    with session() as s:
        for row in s.scalars(select(ImageMeta).where(ImageMeta.file.in_(files))):
            got = row.fetched if row.fetched.tzinfo else row.fetched.replace(tzinfo=dt.timezone.utc)
            if got > fresh_after:
                have[row.file] = row.data
    todo = [f for f in files if f not in have]
    if todo and live.settings.live_enabled:
        got = await _fetch(todo)
        with session() as s:
            for f, data in got.items():
                row = s.get(ImageMeta, f)
                if row is None:
                    s.add(ImageMeta(file=f, data=data))
                else:
                    row.data, row.fetched = data, now()
        have.update(got)
    return have


@router.get('/images')
async def images(ids: str = Query(max_length=1200)):
    """Photo, licence and credit for up to 30 places (Wikidata ids). A place without a free photo maps to null."""
    qids = [q for q in ids.split(',') if re.fullmatch(r'Q\d{1,12}', q)][:30]
    files = {}
    for q in qids:
        p = geo.place(q)
        if p and p.get('image'):
            files[q] = p['image']
    meta = await for_files(list(files.values()))
    return {'images': {q: meta.get(files.get(q, '')) if q in files else None for q in qids},
            'source': 'Wikimedia Commons (each photo under its own free licence)'}
