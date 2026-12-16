"""Hospitals and police stations in India from Wikidata (CC0), to add to the GeoNames help points."""
import json, sys, time, urllib.parse, urllib.request
UA = 'AagahDataBuild/0.2 (safety-first travel planner for India; data build script)'
CLASSES = {'hospital': ['Q16917', 'Q1059324', 'Q1774898', 'Q11446224', 'Q64578911'], 'police': ['Q861951']}
Q = """SELECT ?item ?en ?coord WHERE { ?item wdt:P31 wd:%s ; wdt:P17 wd:Q668 ; wdt:P625 ?coord .
  ?item rdfs:label ?en FILTER(LANG(?en) = "en") }"""
out, seen = open(sys.argv[1], 'w'), set()
for kind, classes in CLASSES.items():
    for cls in classes:
        url = 'https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': Q % cls, 'format': 'json'})
        rows = []
        for attempt in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=180) as r:
                    rows = json.load(r)['results']['bindings']
                break
            except Exception as e:
                print('retry', e); time.sleep(10 * (attempt + 1))
        n = 0
        for b in rows:
            qid = b['item']['value'].rsplit('/', 1)[1]
            if qid in seen: continue
            pt = b['coord']['value']
            try:
                lon, lat = map(float, pt[pt.index('(') + 1: pt.index(')')].split())
            except ValueError:
                continue
            seen.add(qid); n += 1
            out.write(json.dumps({'id': qid, 'kind': kind, 'name': b['en']['value'], 'lat': lat, 'lon': lon}) + '\n')
        print(kind, cls, len(rows), n, flush=True)
        time.sleep(2)
print('total', len(seen))
