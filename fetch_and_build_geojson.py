import requests
import json
import sys
import os

QUERY = """[out:json][timeout:90];
(
  way["building"](25.4237,81.7654,25.4367,81.7798);
  relation["building"](25.4237,81.7654,25.4367,81.7798);
  way["highway"](25.4237,81.7654,25.4367,81.7798);
  way["natural"="water"](25.4237,81.7654,25.4367,81.7798);
);
out geom;"""

def osm_to_geojson(osm_data):
    features = []
    for elem in osm_data.get("elements", []):
        tags = elem.get("tags", {})
        elem_type = elem.get("type")
        geometry = elem.get("geometry", [])
        
        if elem_type == "way" and geometry:
            coords = [[pt["lon"], pt["lat"]] for pt in geometry]
            # Check if closed polygon
            if "building" in tags or "natural" in tags:
                if coords[0] != coords[-1]:
                    coords.append(coords[0])
                geom = {"type": "Polygon", "coordinates": [coords]}
            else:
                geom = {"type": "LineString", "coordinates": coords}
            
            features.append({
                "type": "Feature",
                "id": f"way/{elem['id']}",
                "properties": tags,
                "geometry": geom
            })
        elif elem_type == "relation" and "members" in elem:
            # Simple handling for relation buildings
            rings = []
            for m in elem.get("members", []):
                if m.get("type") == "way" and "geometry" in m:
                    ring_coords = [[pt["lon"], pt["lat"]] for pt in m["geometry"]]
                    if ring_coords:
                        if ring_coords[0] != ring_coords[-1]:
                            ring_coords.append(ring_coords[0])
                        rings.append(ring_coords)
            if rings:
                features.append({
                    "type": "Feature",
                    "id": f"relation/{elem['id']}",
                    "properties": tags,
                    "geometry": {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}
                })
    return {"type": "FeatureCollection", "features": features}

def main():
    print("Requesting OSM data from Overpass API for IIITA coordinates...")
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]
    headers = {
        "User-Agent": "IIITA-Night-Escape-Game/1.0 (Educational campus project)"
    }
    data = None
    for url in endpoints:
        try:
            print(f"Trying {url}...")
            resp = requests.post(url, data={"data": QUERY}, headers=headers, timeout=40)
            if resp.status_code == 200:
                data = resp.json()
                print(f"Success from {url}!")
                break
            else:
                print(f"Got status {resp.status_code}: {resp.text[:100]}")
        except Exception as e:
            print(f"Error connecting to {url}: {e}")

    if not data:
        print("Could not fetch from any endpoint.")
        sys.exit(1)

    print(f"Received {len(data.get('elements', []))} elements.")
    geojson = osm_to_geojson(data)
    with open("export.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson, f, indent=2)
    print(f"Generated export.geojson with {len(geojson['features'])} features.")

if __name__ == "__main__":
    main()
