import sys, zipfile, collections, csv, io
dump, alt = sys.argv[1], sys.argv[2]
COLS = ['geonameid','name','asciiname','alternatenames','latitude','longitude','fclass','fcode','country','cc2','admin1','admin2','admin3','admin4','population','elevation','dem','timezone','modified']
cnt = collections.Counter()
with zipfile.ZipFile(dump) as z, z.open('IN.txt') as f:
    for line in io.TextIOWrapper(f, encoding='utf-8'):
        r = line.rstrip('\n').split('\t')
        cnt[(r[6], r[7])] += 1
wk = {}
with zipfile.ZipFile(alt) as z, z.open('IN.txt') as f:
    for line in io.TextIOWrapper(f, encoding='utf-8'):
        r = line.rstrip('\n').split('\t')
        if len(r) > 3 and r[2] == 'wkdt':
            wk[r[1]] = r[3]
print('features', sum(cnt.values()), 'with wikidata', len(wk))
for k, v in cnt.most_common(70):
    print(k, v)
