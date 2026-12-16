"""Fetch licence and credit for every place photo once, so the app does not ask Wikimedia Commons per page view.

Reads the Commons file names (Wikidata P18) from api/aagah_api/data/aagah.sqlite and writes
api/aagah_api/data/image_licences.json.gz: {file: metadata or null}. null means the file is missing or not
freely licensed, and the app shows no photo for that place.

Polite to Wikimedia: one request at a time, 40 files per request, a pause between requests, Retry-After honoured,
and a descriptive User-Agent as Wikimedia's API etiquette asks. Safe to stop and run again: it resumes.

    python data/build/fetch_image_licences.py            (from the repo root, with the API's virtualenv)
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'api'))
from aagah_api.images import API, CARD_W, parse  # noqa: E402

DB = ROOT / 'api' / 'aagah_api' / 'data' / 'aagah.sqlite'
OUT = ROOT / 'api' / 'aagah_api' / 'data' / 'image_licences.json.gz'
UA = 'AagahTravelSafety/0.1 (https://github.com/pg1575/aagah; data build, contact via repository)'
PAUSE_S = 2.0


def main() -> None:
    files = [r[0] for r in sqlite3.connect(f'file:{DB}?mode=ro', uri=True).execute(
        "SELECT DISTINCT image FROM places WHERE image IS NOT NULL AND image != '' ORDER BY image")]
    done: dict = json.loads(gzip.decompress(OUT.read_bytes())) if OUT.exists() else {}
    todo = [f for f in files if f not in done]
    print(f'{len(files)} files, {len(done)} already done, {len(todo)} to fetch', flush=True)
    with httpx.Client(headers={'User-Agent': UA}, timeout=30) as http:
        i = 0
        while i < len(todo):
            chunk, size = [], 0                     # 40 files, but keep the request small for long non-Latin names
            for f in todo[i:i + 40]:
                size += len(f.encode()) * 3 + 10
                if chunk and size > 6000:
                    break
                chunk.append(f)
            r = http.post(API, data={'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'maxlag': 5,
                                      'iiprop': 'url|extmetadata|size|mime', 'iiurlwidth': CARD_W,
                                      'titles': '|'.join(f'File:{f}' for f in chunk)})
            if r.status_code == 429 or r.status_code >= 500 or 'maxlag' in r.text[:200]:
                wait = int(r.headers.get('Retry-After', '60') or 60)
                print(f'  {r.status_code}: waiting {wait} s', flush=True)
                time.sleep(min(wait, 600))
                continue
            r.raise_for_status()
            q = r.json().get('query', {})
            norm = {x['to']: x['from'] for x in q.get('normalized', [])}
            for page in q.get('pages', {}).values():
                title = norm.get(page.get('title'), page.get('title', ''))
                m = parse(page)
                if m:
                    m.pop('retrieved', None)
                    m['retrieved'] = time.strftime('%Y-%m-%d')
                done[title.removeprefix('File:')] = m
            for f in chunk:
                done.setdefault(f, None)
            i += len(chunk)
            if i % 400 < 40:
                OUT.write_bytes(gzip.compress(json.dumps(done, ensure_ascii=False).encode()))
                print(f'  {i}/{len(todo)}', flush=True)
            time.sleep(PAUSE_S)
    OUT.write_bytes(gzip.compress(json.dumps(done, ensure_ascii=False).encode()))
    ok = sum(1 for v in done.values() if v)
    print(f'done: {ok} usable of {len(done)}; written {OUT}')


if __name__ == '__main__':
    main()
