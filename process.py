#!/usr/bin/env python3
"""
Turn an OpenStreetMap GeoJSON export (from Overpass Turbo) into campus.json,
the compact file the game loads.

  python process.py                             -> uses data/osm/export.geojson
  python process.py data/osm/export.geojson     -> writes campus.json
  python process.py --list                      -> lists named buildings with x,z and lat,lng

Needs:  pip install shapely
Settings (origin, landmarks, guards) live in game_config.json.
"""
import json
import math
import os
import sys

from shapely.geometry import LineString, MultiLineString, Point, Polygon, shape
from shapely.ops import nearest_points, unary_union
from shapely.validation import make_valid

CFG_FILE = "game_config.json"
OUT_FILE = "campus.json"
DEFAULT_GEOJSON = os.path.join("data", "osm", "export.geojson")

ROAD_TYPES = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
              "residential", "service", "living_street", "road", "primary_link"}
PATH_TYPES = {"footway", "path", "pedestrian", "steps", "cycleway", "track", "corridor"}


def load_cfg():
    with open(CFG_FILE, encoding="utf-8") as f:
        return json.load(f)


class Proj:
    """lat/lng -> meters from campus origin. x = east, z = south."""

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

    t = geom.get("type")
    if t == "Point":
        return {"type": "Point", "coordinates": pt(geom["coordinates"])}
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


def infer_building_name(tags):
    if tags.get("name"):
        return tags["name"]
    if tags.get("amenity") == "library":
        return "Central Library"
    if tags.get("amenity") == "cafe":
        return "Cafeteria"
    if tags.get("amenity") == "place_of_worship":
        return "Mandir"
    if tags.get("man_made") == "storage_tank":
        return "Water Tank"
    return ""


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    gj_path = args[0] if args else (DEFAULT_GEOJSON if os.path.exists(DEFAULT_GEOJSON) else "export.geojson")
    if not os.path.exists(gj_path):
        print(__doc__)
        sys.exit(1)

    cfg = load_cfg()
    proj = Proj(cfg["origin"]["lat"], cfg["origin"]["lng"])

    with open(gj_path, encoding="utf-8") as f:
        gj = json.load(f)

    raw_buildings = []
    named_points = []
    roads, road_geoms = [], []
    wall_lines = []
    zones = []
    campus_poly = None

    for feat in gj.get("features", []):
        tags = feat.get("properties", {})
        tags = tags.get("tags", tags)
        pg = project_geom(feat.get("geometry") or {}, proj)
        if not pg:
            continue
        g = shape(pg)

        if g.geom_type == "Point" and tags.get("name") and "place" not in tags:
            named_points.append((tags["name"], g))
            continue

        if tags.get("amenity") == "university" and g.geom_type == "Polygon":
            campus_poly = make_valid(g)
            zones.append({
                "type": "campus",
                "name": tags.get("short_name", "IIITA"),
                "pts": [[r1(x), r1(z)] for x, z in list(campus_poly.exterior.coords)[:-1]],
            })
            if tags.get("barrier") == "wall":
                wall_lines.append(LineString(campus_poly.exterior.coords))
            continue

        if "barrier" in tags and g.geom_type in ("LineString", "Polygon"):
            if tags["barrier"] in ("wall", "fence"):
                wall_lines.append(g if g.geom_type == "LineString" else LineString(g.exterior.coords))
            continue

        if tags.get("leisure") in ("garden", "pitch") and g.geom_type == "Polygon":
            p = make_valid(g).simplify(0.4)
            ztype = "basketball" if tags.get("sport") == "basketball" else tags["leisure"]
            zones.append({
                "type": ztype,
                "name": tags.get("name", ""),
                "pts": [[r1(x), r1(z)] for x, z in list(p.exterior.coords)[:-1]],
            })
            continue

        if tags.get("natural") == "water" and g.geom_type in ("Polygon", "MultiPolygon"):
            g = make_valid(g).simplify(0.4)
            parts = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
            for p in parts:
                if p.area >= 20:
                    zones.append({"type": "water", "name": tags.get("name", ""), "pts": [[r1(x), r1(z)] for x, z in list(p.exterior.coords)[:-1]]})
            continue

        if "building" in tags and tags.get("man_made") != "storage_tank" and g.geom_type in ("Polygon", "MultiPolygon"):
            g = make_valid(g).simplify(0.4)
            parts = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
            bname = infer_building_name(tags)
            for p in parts:
                if p.area < 12:
                    continue
                raw_buildings.append((bname, r1(height_of(tags)), p))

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
                road_geoms.append(ln)

    # Enrich unnamed buildings from OSM Point nodes inside them (e.g. BH-5) or config overrides
    name_overrides = cfg.get("building_names", {})
    buildings, polys_for_lookup = [], []

    # Hostel enclosure polygon (BH-5, BH-1..BH-4, KV) across IIITA Rd
    hostel_zone = Polygon([(-340, 120), (60, 270), (20, 410), (-260, 405), (-345, 220)])

    for bname, h, p in raw_buildings:
        if not bname:
            for pt_name, pt_geom in named_points:
                if p.contains(pt_geom) or p.distance(pt_geom) < 12:
                    bname = pt_name
                    break
        if not bname and name_overrides:
            for ov_name, ov_pt in name_overrides.items():
                ox, oz = (proj.fwd(ov_pt["lng"], ov_pt["lat"]) if "lat" in ov_pt else (ov_pt["x"], ov_pt["z"]))
                pt_ov = Point(ox, oz)
                if p.contains(pt_ov) or p.distance(pt_ov) < 12:
                    bname = ov_name
                    break

        is_campus = True
        if campus_poly is not None:
            c = p.centroid
            is_campus = campus_poly.intersects(c) or hostel_zone.contains(c)

        entry = {
            "name": bname,
            "h": h,
            "pts": [[r1(x), r1(z)] for x, z in list(p.exterior.coords)[:-1]],
        }
        if not is_campus:
            entry["out"] = 1
        buildings.append(entry)
        polys_for_lookup.append((bname, p))

    if "--list" in sys.argv:
        print(f"{len(polys_for_lookup)} buildings. Named ones:")
        for name, p in polys_for_lookup:
            if not name:
                continue
            c = p.centroid
            lat, lng = proj.inv(c.x, c.y)
            print(f"  {name:40s} x={c.x:7.1f} z={c.y:7.1f}   lat={lat:.6f} lng={lng:.6f}")
        return

    # Carve clean gate gaps only where roads actually cross perimeter walls
    walls = []
    if wall_lines:
        road_net = unary_union(road_geoms) if road_geoms else None
        for wl in wall_lines:
            if road_net is not None:
                crossings = wl.intersection(road_net)
                clipped = wl.difference(crossings.buffer(5.5)) if not crossings.is_empty else wl
            else:
                clipped = wl
            parts = ([clipped] if clipped.geom_type == "LineString"
                     else [g for g in getattr(clipped, "geoms", []) if g.geom_type == "LineString"])
            for seg in parts:
                if seg.length >= 4:
                    walls.append([[r1(x), r1(z)] for x, z in seg.coords])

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
        entry = {"id": lm.get("id"), "name": lm.get("name"), "type": lm.get("type", "poi"),
                 "r": lm.get("r", 7), "x": r1(x), "z": r1(z)}
        if "angle" in lm:
            entry["angle"] = lm["angle"]
        landmarks.append(entry)

    guards = []
    for gd in cfg.get("guards", []):
        pts = [resolve(p) for p in gd["patrol"]]
        guards.append({"patrol": [[r1(x), r1(z)] for x, z in pts]})

    out = {"origin": cfg["origin"], "buildings": buildings, "roads": roads,
           "walls": walls, "zones": zones, "landmarks": landmarks, "guards": guards}
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    kb = len(json.dumps(out, separators=(",", ":"))) / 1024
    print(f"wrote {OUT_FILE}: {len(buildings)} buildings, {len(roads)} roads, "
          f"{len(walls)} wall segs, {len(zones)} zones, {len(landmarks)} landmarks, {len(guards)} guards ({kb:.0f} KB)")


if __name__ == "__main__":
    main()
