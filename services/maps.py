"""
Real-map routing with free, keyless OpenStreetMap services:

  Nominatim     - OpenStreetMap search; finds hospitals near a point
  Overpass API  - raw OpenStreetMap data; backup hospital source
  OSRM          - fastest driving route on the real road network

Plan for one emergency:
  1. Find hospitals within about SEARCH_RADIUS_M (Nominatim, else Overpass).
  2. Keep the CANDIDATES closest by straight-line distance. The closest
     hospital in a straight line is often NOT the fastest to reach (rivers,
     one-way streets, flyovers), so we compare several.
  3. Ask OSRM for a driving route to each and pick the shortest duration.

Every network call goes through one `fetch_json` function, which tests
replace with a fake so they run offline.
"""

import json
import math
import urllib.parse
import urllib.request

# Public Overpass servers are free and often busy, so try each in turn.
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"
USER_AGENT = "emergency-routing-demo/1.0"   # public APIs ask clients to identify themselves
SEARCH_RADIUS_M = 6000
CANDIDATES = 3
TIMEOUT_S = 20


class MapServiceError(Exception):
    """A map service failed or returned nothing usable."""


def fetch_json(url, data=None):
    """GET (or POST when data is given) and parse JSON. The only network code here."""
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return json.loads(r.read().decode())
    except Exception as e:                    # timeouts, HTTP errors, bad JSON
        raise MapServiceError(f"{url.split('/')[2]} failed: {e}") from e


def haversine_m(lat1, lon1, lat2, lon2):
    """Straight-line distance in metres between two points on Earth."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _from_nominatim(lat, lon, fetch):
    """OpenStreetMap's search: places tagged amenity=hospital inside a box around the point."""
    d = SEARCH_RADIUS_M / 111_000                  # metres -> degrees (roughly)
    params = urllib.parse.urlencode({
        "q": "hospital", "format": "jsonv2", "limit": 40, "bounded": 1,
        "viewbox": f"{lon - d},{lat + d},{lon + d},{lat - d}",   # left,top,right,bottom
    })
    results = fetch(f"{NOMINATIM_URL}?{params}")
    return [(r.get("name") or "", float(r["lat"]), float(r["lon"]))
            for r in results
            if r.get("category") == "amenity" and r.get("type") == "hospital"]


def _from_overpass(lat, lon, fetch):
    """Overpass query over raw OpenStreetMap data; tries each public server."""
    query = (f'[out:json][timeout:15];('
             f'node["amenity"="hospital"](around:{SEARCH_RADIUS_M},{lat},{lon});'
             f'way["amenity"="hospital"](around:{SEARCH_RADIUS_M},{lat},{lon});'
             f');out center 40;')
    errors = []
    for url in OVERPASS_URLS:
        try:
            data = fetch(url, {"data": query})
            break
        except MapServiceError as e:
            errors.append(str(e))
    else:                                  # the loop ended without a break: all failed
        raise MapServiceError("; ".join(errors))
    found = []
    for el in data.get("elements", []):
        # A node has lat/lon; a way (a building outline) has a "center" instead.
        h_lat = el.get("lat", el.get("center", {}).get("lat"))
        h_lon = el.get("lon", el.get("center", {}).get("lon"))
        if h_lat is not None and h_lon is not None:
            found.append((el.get("tags", {}).get("name") or "", h_lat, h_lon))
    return found


HOSPITAL_SOURCES = [_from_nominatim, _from_overpass]


def find_hospitals(lat, lon, fetch=fetch_json):
    """
    Hospitals near (lat, lon), closest first by straight-line distance.
    Uses the first source that answers with at least one hospital.
    """
    errors = []
    for source in HOSPITAL_SOURCES:
        try:
            found = source(lat, lon, fetch)
        except MapServiceError as e:
            errors.append(f"{source.__name__}: {e}")
            continue
        if found:
            break
    else:
        if errors:
            raise MapServiceError("hospital search unavailable (" + "; ".join(errors) + ")")
        return []
    hospitals = [{"name": name or "Unnamed hospital", "lat": h_lat, "lon": h_lon,
                  "straight_m": round(haversine_m(lat, lon, h_lat, h_lon))}
                 for name, h_lat, h_lon in found]
    hospitals.sort(key=lambda h: h["straight_m"])
    return hospitals


def describe_step(step):
    """Turn one OSRM step into a sentence: 'Turn left onto MG Road'."""
    m = step.get("maneuver", {})
    kind, modifier = m.get("type", ""), m.get("modifier", "")
    road = step.get("name") or "the road"
    if kind == "depart":
        return f"Start on {road}"
    if kind == "arrive":
        return "Arrive at the hospital"
    if kind in ("roundabout", "rotary"):
        return f"At the roundabout, take exit {m.get('exit', 1)} onto {road}"
    if modifier:
        return f"{'Continue' if modifier == 'straight' else 'Turn ' + modifier} onto {road}"
    return f"Continue on {road}"


def drive_route(lat, lon, h_lat, h_lon, fetch=fetch_json):
    """Fastest driving route from a point to a hospital, via OSRM."""
    coords = f"{lon},{lat};{h_lon},{h_lat}"        # OSRM wants lon,lat order
    data = fetch(OSRM_URL + coords + "?overview=full&geometries=geojson&steps=true")
    if data.get("code") != "Ok" or not data.get("routes"):
        raise MapServiceError(f"no route found ({data.get('code')})")
    route = data["routes"][0]
    steps = [s for leg in route["legs"] for s in leg["steps"]]
    return {
        "duration_s": round(route["duration"]),
        "distance_m": round(route["distance"]),
        # GeoJSON is [lon, lat]; Leaflet wants [lat, lon].
        "line": [[pt[1], pt[0]] for pt in route["geometry"]["coordinates"]],
        "steps": [{"text": describe_step(s), "distance_m": round(s.get("distance", 0))}
                  for s in steps],
    }


def best_hospital_route(lat, lon, fetch=fetch_json):
    """
    Returns {"best": {...hospital + route}, "compared": [...each candidate]}.
    Raises MapServiceError if no hospital is found or none is reachable.
    """
    hospitals = find_hospitals(lat, lon, fetch)[:CANDIDATES]
    if not hospitals:
        raise MapServiceError(f"no hospitals mapped within {SEARCH_RADIUS_M // 1000} km")
    compared = []
    for h in hospitals:
        try:
            compared.append({**h, **drive_route(lat, lon, h["lat"], h["lon"], fetch)})
        except MapServiceError:
            continue                  # one unreachable hospital shouldn't sink the rest
    if not compared:
        raise MapServiceError("could not route to any nearby hospital")
    best = min(compared, key=lambda c: c["duration_s"])
    summary = [{k: c[k] for k in ("name", "lat", "lon", "straight_m", "duration_s", "distance_m")}
               for c in compared]
    return {"best": best, "compared": summary}
