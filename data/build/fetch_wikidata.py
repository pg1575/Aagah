"""Fetch places worth visiting in India from Wikidata (CC0), one class at a time.

Writes one JSON line per item: id, kind, class, name (en), name_hi, description, lat, lon,
sitelinks (how many Wikipedia language editions cover it: our popularity signal), heritage
(designations such as UNESCO World Heritage Site) and image (a Wikimedia Commons file name).

Usage: python fetch_wikidata.py OUT.jsonl
"""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = 'AagahDataBuild/0.2 (safety-first travel planner for India; data build script)'
ENDPOINT = 'https://query.wikidata.org/sparql'

# kind -> Wikidata classes (direct instance of)
KINDS = {
    'destination': ['Q2393184', 'Q1200957', 'Q11271835', 'Q1549591', 'Q515', 'Q58339518', 'Q3957'],
    'nature': ['Q46169', 'Q1377575', 'Q473972', 'Q2714144', 'Q34038', 'Q23397', 'Q131681', 'Q187223', 'Q35666',
               'Q39816', 'Q8502', 'Q54050', 'Q133056', 'Q35509', 'Q23442', 'Q40080', 'Q12323'],
    'garden': ['Q1107656', 'Q22698', 'Q43501'],
    'heritage': ['Q1785071', 'Q57831', 'Q57821', 'Q16560', 'Q839954', 'Q162875', 'Q381885', 'Q4989906',
                 'Q1473950', 'Q15661340', 'Q53060', 'Q180987'],
    'spiritual': ['Q842402', 'Q44539', 'Q2613100', 'Q32815', 'Q16970', 'Q2977', 'Q56242215', 'Q120560',
                  'Q337986', 'Q54074585', 'Q1559394', 'Q58621988', 'Q15135589', 'Q1010155'],
    'museum': ['Q33506', 'Q17431399', 'Q207694'],
}

QUERY = """SELECT ?item ?en ?hi ?desc ?coord ?links (GROUP_CONCAT(DISTINCT ?hl; separator="|") AS ?heritage) (SAMPLE(?img) AS ?image) WHERE {
  ?item wdt:P31 wd:%s ; wdt:P17 wd:Q668 ; wdt:P625 ?coord ; wikibase:sitelinks ?links .
  FILTER(?links >= %d)
  OPTIONAL { ?item rdfs:label ?en FILTER(LANG(?en) = "en") }
  OPTIONAL { ?item rdfs:label ?hi FILTER(LANG(?hi) = "hi") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item wdt:P1435 ?h . ?h rdfs:label ?hl FILTER(LANG(?hl) = "en") }
  OPTIONAL { ?item wdt:P18 ?img }
} GROUP BY ?item ?en ?hi ?desc ?coord ?links"""


def run(query: str) -> list[dict]:
    url = ENDPOINT + '?' + urllib.parse.urlencode({'query': query, 'format': 'json'})
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)['results']['bindings']
        except Exception as e:  # noqa: BLE001 - retry on timeouts and 429s
            print('  retry', attempt + 1, type(e).__name__, e, flush=True)
            time.sleep(10 * (attempt + 1))
    return []


def main(out_path: str) -> None:
    seen = set()
    with open(out_path, 'w', encoding='utf-8') as out:
        for kind, classes in KINDS.items():
            for cls in classes:
                # towns and cities are many: keep the ones with some coverage
                min_links = 3 if kind == 'destination' and cls in ('Q3957', 'Q58339518', 'Q515') else 1
                rows = run(QUERY % (cls, min_links))
                n = 0
                for b in rows:
                    qid = b['item']['value'].rsplit('/', 1)[1]
                    if qid in seen or 'en' not in b:
                        continue
                    pt = b['coord']['value']           # "Point(lon lat)"
                    try:
                        lon, lat = map(float, pt[pt.index('(') + 1: pt.index(')')].split())
                    except ValueError:
                        continue
                    if not (6 <= lat <= 37.5 and 68 <= lon <= 97.5):
                        continue
                    seen.add(qid)
                    img = b.get('image', {}).get('value', '')
                    out.write(json.dumps({
                        'id': qid, 'kind': kind, 'class': cls, 'name': b['en']['value'],
                        'name_hi': b.get('hi', {}).get('value'), 'description': b.get('desc', {}).get('value'),
                        'lat': lat, 'lon': lon, 'sitelinks': int(b['links']['value']),
                        'heritage': [h for h in b.get('heritage', {}).get('value', '').split('|') if h],
                        'image': urllib.parse.unquote(img.rsplit('/', 1)[1]) if img else None,
                    }, ensure_ascii=False) + '\n')
                    n += 1
                print(kind, cls, 'rows', len(rows), 'new', n, flush=True)
                time.sleep(2)
    print('total', len(seen))


if __name__ == '__main__':
    main(sys.argv[1])
