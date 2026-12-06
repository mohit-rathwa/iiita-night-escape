#!/usr/bin/env python3
"""
Turn an OpenStreetMap GeoJSON export (from Overpass Turbo) into campus.json,
the small file the game loads.

  python process.py export.geojson              -> writes campus.json
  python process.py export.geojson --list       -> lists named buildings with x,z and lat,lng
                                                   (use it to place landmarks on real buildings)

Needs:  pip install shapely
Settings (origin, landmarks, guards) live in game_config.json.
"""
import json
import math
import sys

from shapely.geometry import Point, Polygon, shape
from shapely.ops import nearest_points
from shapely.validation import make_valid

CFG_FILE = "game_config.json"
OUT_FILE = "campus.json"

ROAD_TYPES = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
              "residential", "service", "living_street", "road"}
PATH_TYPES = {"footway", "path", "pedestrian", "steps", "cycleway", "track", "corridor"}


def load_cfg():
    with open(CFG_FILE, encoding="utf-8") as f:
        return json.load(f)


class Proj:

    def __init__(self, lat0, lng0):
        self.lat0, self.lng0 = lat0, lng0
        self.kx = 111320.0 * math.cos(math.radians(lat0))
        self.kz = 110540.0

    def fwd(self, lng, lat):
        return ((lng - self.lng0) * self.kx, -(lat - self.lat0) * self.kz)

    def inv(self, x, z):
        return (self.lat0 - z / self.kz, self.lng0 + x / self.kx)


def project_geom(geom, proj):
    def pt(c):
        return proj.fwd(c[0], c[1])

    t = geom["type"]
    if t == "Polygon":
        return {"type": "Polygon", "coordinates": [[pt(c) for c in ring] for ring in geom["coordinates"]]}
    if t == "MultiPolygon":
        return {"type": "MultiPolygon",
                "coordinates": [[[pt(c) for c in ring] for ring in poly] for poly in geom["coordinates"]]}
    if t == "LineString":
        return {"type": "LineString", "coordinates": [pt(c) for c in geom["coordinates"]]}
    if t == "MultiLineString":
        return {"type": "MultiLineString", "coordinates": [[pt(c) for c in line] for line in geom["coordinates"]]}
    return None


def height_of(tags):
    h = tags.get("height")
    if h:
        try:
            return max(3.0, float(str(h).replace("m", "").strip()))
        except ValueError:
            pass
    lv = tags.get("building:levels")
    if lv:
        try:
            return max(3.0, float(lv) * 3.2)
        except ValueError:
            pass
    return 9.0


def r1(v):
    return round(v, 1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cfg = load_cfg()
    proj = Proj(cfg["origin"]["lat"], cfg["origin"]["lng"])

    with open(sys.argv[1], encoding="utf-8") as f:
        gj = json.load(f)

    buildings, roads, polys_for_lookup = [], [], []

    for feat in gj.get("features", []):
        tags = feat.get("properties", {})
        tags = tags.get("tags", tags)  # overpass-turbo puts tags straight in properties
        pg = project_geom(feat.get("geometry") or {"type": None}, proj)
        if not pg:
            continue
        g = shape(pg)

        if "building" in tags and g.geom_type in ("Polygon", "MultiPolygon"):
            g = make_valid(g).simplify(0.4)
            parts = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
            for p in parts:
                if p.area < 12:
                    continue
                buildings.append({
                    "name": tags.get("name", ""),
                    "h": r1(height_of(tags)),
                    "pts": [[r1(x), r1(z)] for x, z in list(p.exterior.coords)[:-1]],
                })
                polys_for_lookup.append((tags.get("name", ""), p))

        elif "highway" in tags and g.geom_type in ("LineString", "MultiLineString"):
            kind = tags["highway"]
            if kind in ROAD_TYPES:
                rt = "road"
            elif kind in PATH_TYPES:
                rt = "path"
            else:
                continue
            lines = [g] if g.geom_type == "LineString" else list(g.geoms)
            for ln in lines:
                ln = ln.simplify(0.5)
                if ln.length < 3:
                    continue
                roads.append({"type": rt, "pts": [[r1(x), r1(z)] for x, z in ln.coords]})

    if "--list" in sys.argv:
        print(f"{len(polys_for_lookup)} buildings. Named ones:")
        for name, p in polys_for_lookup:
            if not name:
                continue
            c = p.centroid
            lat, lng = proj.inv(c.x, c.y)
            print(f"  {name:40s} x={c.x:7.1f} z={c.y:7.1f}   lat={lat:.6f} lng={lng:.6f}")
        return

    def resolve(item):
        """item may be {x,z}, {lat,lng} or {near_building:'name part'} -> (x,z)"""
        if "near_building" in item:
            key = item["near_building"].lower()
            for name, p in polys_for_lookup:
                if key in name.lower():
                    ring = p.buffer(3).exterior
                    return nearest_points(ring, Point(0, 0))[0].coords[0]
            print(f"  ! no building matching '{item['near_building']}'")
            return (0.0, 0.0)
        if "lat" in item:
            return proj.fwd(item["lng"], item["lat"])
        return (item["x"], item["z"])

    all_polys = [p for _, p in polys_for_lookup]

    landmarks = []
    for lm in cfg.get("landmarks", []):
        x, z = resolve(lm)
        if any(p.contains(Point(x, z)) for p in all_polys):
            print(f"  ! landmark '{lm.get('name')}' is inside a building - move it outside")
        landmarks.append({"id": lm.get("id"), "name": lm.get("name"), "type": lm.get("type", "poi"),
                          "r": lm.get("r", 7), "x": r1(x), "z": r1(z)})

    guards = []
    for gd in cfg.get("guards", []):
        pts = [resolve(p) for p in gd["patrol"]]
        guards.append({"patrol": [[r1(x), r1(z)] for x, z in pts]})

    out = {"origin": cfg["origin"], "buildings": buildings, "roads": roads,
           "landmarks": landmarks, "guards": guards}
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    kb = len(json.dumps(out, separators=(",", ":"))) / 1024
    print(f"wrote {OUT_FILE}: {len(buildings)} buildings, {len(roads)} roads, "
          f"{len(landmarks)} landmarks, {len(guards)} guards ({kb:.0f} KB)")


if __name__ == "__main__":
    main()
