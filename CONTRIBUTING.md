# Contributing to IIITA Night Escape

Thanks for wanting to improve the game! Read this before opening a PR.

## Stack & rules

| Layer | Technology |
|---|---|
| Map source | OpenStreetMap (ODbL licence — keep attribution) |
| Map pipeline | Python 3.10+ · Shapely · `process.py` |
| Game engine | Three.js (CDN, no build step) |
| Entry point | `index.html` — single self-contained file |
| Config | `game_config.json` (landmarks, guard routes) |
| Validation | `validate.py` — must pass with **0 errors** before every commit |

No frameworks, no bundlers, no build steps. Everything must run from a plain `python -m http.server 8000`.

## Fictional characters only

- No real student or staff names, faces, room numbers, or personal details.
- Guards are fictional wardens; fictionalise all character names.

## Development workflow

```bash
# 1. Install dependency
pip install shapely

# 2. Edit game_config.json (landmarks / patrols)

# 3. Validate — must exit 0
python validate.py

# 4. Regenerate campus.json
python process.py data/osm/export.geojson

# 5. Test in browser
python -m http.server 8000
# open http://localhost:8000

# 6. Commit
```

## Refreshing the OSM map data

1. Go to https://overpass-turbo.eu and paste `data/osm/query.txt`.
2. Click **Run → Export → GeoJSON → Download**.
3. Save as `data/osm/export.geojson`.
4. Run `python validate.py && python process.py data/osm/export.geojson`.

Alternatively run `python fetch_and_build_geojson.py` (requires network).

## What needs help

- [ ] Guard pathfinding improvements (smoother corners)
- [ ] Mobile touch-control polish
- [ ] Interior floor plans for CC3 and BH-1
- [ ] Sound: ambient night cricket audio
- [ ] Collectibles / side quests
- [ ] GitHub Pages deploy action

## Commit style

```
fix: guard patrol waypoint outside building
feat: add virtual joystick for mobile
data: refresh OSM export Nov 2026
```

## Licence

Code: MIT. Map data: © OpenStreetMap contributors (ODbL).
