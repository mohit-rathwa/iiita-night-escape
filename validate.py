#!/usr/bin/env python3
"""
validate.py — sanity-check game_config.json against the GeoJSON campus map.

Checks:
  1. Every landmark resolves to a valid (x, z) position.
  2. No landmark sits inside a building polygon.
  3. Every guard patrol waypoint resolves without error.
  4. No patrol waypoint is inside a building.
  5. At least one 'start', one 'objective' landmark exist.
  6. The start and objective are not the same location.

Usage:
    python validate.py                    # uses export.geojson in data/osm/
    python validate.py path/to/file.geojson
"""
import json
import math
import sys
import os

from shapely.geometry import Point, shape
from shapely.validation import make_valid

# ── locate geojson ──────────────────────────────────────────────────────────
GEOJSON = sys.argv[1] if len(sys.argv) > 1 else os.path.join("data", "osm", "export.geojson")
if not os.path.exists(GEOJSON):
    GEOJSON = "export.geojson"
CFG_FILE = "game_config.json"

errors, warnings = [], []

def err(msg):  errors.append(f"  ERROR: {msg}")
def warn(msg): warnings.append(f"  WARN : {msg}")


# ── load config ──────────────────────────────────────────────────────────────
with open(CFG_FILE, encoding="utf-8") as f:
    cfg = json.load(f)

origin = cfg.get("origin", {})
lat0, lng0 = origin.get("lat", 0), origin.get("lng", 0)
kx = 111320.0 * math.cos(math.radians(lat0))
kz = 110540.0

def fwd(lng, lat):
    return ((lng - lng0) * kx, -(lat - lat0) * kz)


# ── build building polygons ──────────────────────────────────────────────────
def project_coords(coords):
    return [fwd(c[0], c[1]) for c in coords]

def project_geom(geom):
    t = geom.get("type")
    c = geom.get("coordinates", [])
    if t == "Polygon":
        return {"type": "Polygon", "coordinates": [project_coords(r) for r in c]}
    if t == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": [[project_coords(r) for r in poly] for poly in c]}
    return None

print(f"Loading {GEOJSON} …")
with open(GEOJSON, encoding="utf-8") as f:
    gj = json.load(f)

polys = []
for feat in gj.get("features", []):
    tags = feat.get("properties", {})
    if "building" not in tags or tags.get("man_made") == "storage_tank":
        continue
    geom = feat.get("geometry") or {}
    pg = project_geom(geom)
    if not pg:
        continue
    try:
        s = make_valid(shape(pg))
        parts = [s] if s.geom_type == "Polygon" else list(getattr(s, "geoms", []))
        for p in parts:
            if p.geom_type == "Polygon" and p.area >= 12:
                polys.append((tags.get("name", ""), p))
    except Exception:
        pass

print(f"Loaded {len(polys)} building polygons.")


def inside_building(x, z):
    pt = Point(x, z)
    for name, p in polys:
        if p.contains(pt):
            return name or "(unnamed)"
    return None


def resolve(item):
    if "near_building" in item:
        key = item["near_building"].lower()
        for name, p in polys:
            if key in name.lower():
                c = p.centroid
                return c.x, c.y
        warn(f"near_building '{item['near_building']}' matched nothing")
        return None
    if "lat" in item and "lng" in item:
        return fwd(item["lng"], item["lat"])
    if "x" in item and "z" in item:
        return item["x"], item["z"]
    err(f"Cannot resolve point: {item}")
    return None


# ── validate landmarks ───────────────────────────────────────────────────────
print("\nValidating landmarks …")
types_seen = set()
positions = {}

for lm in cfg.get("landmarks", []):
    lid = lm.get("id", "?")
    lname = lm.get("name", lid)
    ltype = lm.get("type", "poi")
    types_seen.add(ltype)

    pos = resolve(lm)
    if pos is None:
        err(f"Landmark '{lname}' (id={lid}) could not be resolved")
        continue
    x, z = pos
    positions[lid] = (x, z)

    hit = inside_building(x, z)
    if hit:
        err(f"Landmark '{lname}' (id={lid}) is INSIDE building '{hit}' at x={x:.1f} z={z:.1f}")

if "start" not in types_seen:
    err("No landmark with type='start' found")
if "objective" not in types_seen:
    err("No landmark with type='objective' found")

start_ids  = [lm["id"] for lm in cfg["landmarks"] if lm.get("type") == "start"]
obj_ids    = [lm["id"] for lm in cfg["landmarks"] if lm.get("type") == "objective"]
if start_ids and obj_ids:
    sx, sz = positions.get(start_ids[0], (0, 0))
    ox, oz = positions.get(obj_ids[0], (0, 0))
    if math.hypot(sx - ox, sz - oz) < 5:
        err("Start and objective are at the same location!")

# ── validate guard patrols ───────────────────────────────────────────────────
print("Validating guard patrols …")
start_pos = positions.get(start_ids[0]) if start_ids else None
for i, gd in enumerate(cfg.get("guards", [])):
    for j, wp in enumerate(gd.get("patrol", [])):
        pos = resolve(wp)
        if pos is None:
            err(f"Guard {i} waypoint {j} could not be resolved")
            continue
        x, z = pos
        hit = inside_building(x, z)
        if hit:
            warn(f"Guard {i} waypoint {j} is inside building '{hit}' x={x:.1f} z={z:.1f} — move it to a path")
        if j == 0 and start_pos and math.hypot(x - start_pos[0], z - start_pos[1]) < 35:
            err(f"Guard {i} spawns too close to start (<35m) at x={x:.1f} z={z:.1f}")

# ── report ───────────────────────────────────────────────────────────────────
print()
if warnings:
    for w in warnings:
        print(w)
if errors:
    for e in errors:
        print(e)
    print(f"\n✗ {len(errors)} error(s), {len(warnings)} warning(s). Fix before running process.py.")
    sys.exit(1)
else:
    print(f"✓ All checks passed! ({len(warnings)} warning(s))")
    if warnings:
        print("  Review warnings above.")
    sys.exit(0)
