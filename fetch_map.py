import requests
import json
import os

query = """[out:json][timeout:90];
(
  way["building"](25.4237,81.7654,25.4367,81.7798);
  relation["building"](25.4237,81.7654,25.4367,81.7798);
  way["highway"](25.4237,81.7654,25.4367,81.7798);
  way["natural"="water"](25.4237,81.7654,25.4367,81.7798);
);
out geom;"""

url = "https://overpass-api.de/api/interpreter"
print("Fetching OpenStreetMap data for IIITA from Overpass API...")
resp = requests.post(url, data={"data": query}, timeout=60)
resp.raise_for_status()

# Save raw osm json
with open("osm_raw.json", "w", encoding="utf-8") as f:
    f.write(resp.text)
print("Saved osm_raw.json successfully!")
