import json
gj = json.load(open('export.geojson', encoding='utf-8'))
print('features:', len(gj['features']))
tags = [f.get('properties', {}) for f in gj['features']]
named = [t.get('name') for t in tags if t.get('name')]
print('named:', len(named))
for n in sorted(set(named)):
    print(' ', n)
