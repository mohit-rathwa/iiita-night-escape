# IIITA Night Escape 🌙

A 3-D stealth game on the **real IIIT Allahabad (Jhalwa)** campus map. It's past midnight — sneak out from your hostel, grab a bite at the Night Canteen, and get back before 4 AM without being caught by the night patrol.

**[▶ Play on GitHub Pages](https://mohit-rathwa.github.io/iiita-night-escape/)**

---

## Features

| | |
|---|---|
| 🗺️ Real campus | Buildings, roads and paths from OpenStreetMap |
| 🤖 Smart guards | A\* pathfinding — guards never walk through walls |
| 🌿 Stealth | Bushes hide you; crouching shrinks guard FOV |
| 🔔 Clock tower | Chimes every hour and sends guards searching |
| 📱 Mobile-ready | Virtual joystick + run / crouch buttons |
| 🗺️ Minimap | Live radar with guard positions (press **M**) |
| 💡 Street lamps | Procedural lamps along all roads |
| 🚪 Gates | Main Gate and Pocket Gate landmarks |

## Controls

| Key / Touch | Action |
|---|---|
| **WASD** / arrows | Move |
| **Shift** / RUN button | Sprint (noisy — guards hear it) |
| **C** / CROUCH button | Crouch (quiet, shorter guard FOV) |
| **L** | Toggle building labels |
| **M** | Toggle minimap |
| **Enter** | Start / retry |

## Quick start (demo map)

```bash
python -m http.server 8000
# open http://localhost:8000
```

No dependencies needed for the demo — the game falls back to a built-in campus layout if `campus.json` isn't present.

## Use the real IIITA map

```bash
# 1. Install Shapely
pip install shapely

# 2. The GeoJSON is already included:
#    data/osm/export.geojson  (~4 MB, real OSM data)

# 3. Validate config (must be 0 errors)
python validate.py

# 4. Build campus.json
python process.py data/osm/export.geojson

# 5. Serve and play
python -m http.server 8000
```

To refresh the OSM data:
1. Go to https://overpass-turbo.eu
2. Paste the query from `data/osm/query.txt`
3. Run → Export → GeoJSON → save as `data/osm/export.geojson`

Or run `python fetch_and_build_geojson.py` (requires network).

## Project structure

```
index.html              — The complete game (Three.js, no build step)
process.py              — OSM GeoJSON → campus.json pipeline
validate.py             — Sanity-checks game_config.json
game_config.json        — Landmarks and guard patrol routes
campus.json             — Generated; commit it so GitHub Pages works
data/
  osm/
    export.geojson      — Raw OSM map data
    query.txt           — Overpass query to refresh it
.github/workflows/
  deploy.yml            — Validate + deploy to GitHub Pages on push
CONTRIBUTING.md         — How to contribute
```

## Deploy to GitHub Pages

1. Push this folder to a GitHub repo.
2. Settings → Pages → Source: **GitHub Actions**.
3. Push to `main` — the workflow validates, builds `campus.json`, and deploys.

## Tech stack

```
OpenStreetMap → Overpass API
      ↓
  Python + Shapely (process.py)
      ↓
  campus.json  (buildings, roads, landmarks, guards)
      ↓
  Three.js (index.html — single file, no bundler)
      ↓
  GitHub Pages
```

## Known limits / next steps

- Guard pathfinding uses a 5 m grid A\* — smooth but not perfect on narrow passages
- No real-time lights (using baked glow sprites for performance)
- No interior floor plans yet (CC3 / BH-1 planned)
- No touch pinch-to-zoom on minimap yet
- Merge building geometry with BufferGeometryUtils for better mobile FPS

## Licence

Code: **MIT**
Map data: **© OpenStreetMap contributors** (Open Database Licence)
