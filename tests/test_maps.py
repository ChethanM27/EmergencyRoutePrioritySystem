"""
Map-service tests. They never touch the network: each test passes a fake
`fetch` that returns canned JSON shaped like the real APIs' answers.
"""

import unittest

from services import maps
from services.maps import MapServiceError

NOMINATIM = [
    {"name": "Far Hospital", "lat": "17.420", "lon": "78.4867", "category": "amenity", "type": "hospital"},
    {"name": "Near Hospital", "lat": "17.390", "lon": "78.4867", "category": "amenity", "type": "hospital"},
    {"name": "A Pharmacy", "lat": "17.386", "lon": "78.4867", "category": "amenity", "type": "pharmacy"},
]


def osrm(duration, distance=1000):
    return {"code": "Ok", "routes": [{
        "duration": duration, "distance": distance,
        "geometry": {"coordinates": [[78.48, 17.38], [78.49, 17.39]]},
        "legs": [{"steps": [
            {"maneuver": {"type": "depart", "modifier": "left"}, "name": "MG Road", "distance": 400},
            {"maneuver": {"type": "turn", "modifier": "right"}, "name": "", "distance": 600},
            {"maneuver": {"type": "arrive"}, "name": "", "distance": 0},
        ]}],
    }]}


def fake_fetch(durations):
    """durations: hospital latitude -> OSRM duration in seconds."""
    def fetch(url, data=None):
        if "nominatim" in url:
            return NOMINATIM
        if "router.project-osrm.org" in url:
            dest_lat = float(url.split(";")[1].split(",")[1].split("?")[0])
            return osrm(durations[dest_lat])
        raise AssertionError("unexpected URL " + url)
    return fetch


class TestHelpers(unittest.TestCase):
    def test_haversine_one_degree_latitude(self):
        self.assertAlmostEqual(maps.haversine_m(0, 0, 1, 0), 111_195, delta=50)

    def test_describe_steps(self):
        self.assertEqual(maps.describe_step({"maneuver": {"type": "depart"}, "name": "MG Road"}),
                         "Start on MG Road")
        self.assertEqual(maps.describe_step({"maneuver": {"type": "turn", "modifier": "left"}, "name": "NH 44"}),
                         "Turn left onto NH 44")
        self.assertEqual(maps.describe_step({"maneuver": {"type": "roundabout", "exit": 2}, "name": "Ring Rd"}),
                         "At the roundabout, take exit 2 onto Ring Rd")
        self.assertEqual(maps.describe_step({"maneuver": {"type": "arrive"}}), "Arrive at the hospital")


class TestFindHospitals(unittest.TestCase):
    def test_sorted_by_distance_and_filtered(self):
        found = maps.find_hospitals(17.385, 78.4867, fetch=fake_fetch({}))
        self.assertEqual([h["name"] for h in found], ["Near Hospital", "Far Hospital"])  # no pharmacy

    def test_falls_back_to_overpass(self):
        def fetch(url, data=None):
            if "nominatim" in url:
                raise MapServiceError("down")
            return {"elements": [{"type": "way", "center": {"lat": 17.39, "lon": 78.48},
                                  "tags": {"name": "Backup Hospital"}}]}
        found = maps.find_hospitals(17.385, 78.4867, fetch=fetch)
        self.assertEqual(found[0]["name"], "Backup Hospital")

    def test_all_sources_down(self):
        def fetch(url, data=None):
            raise MapServiceError("down")
        with self.assertRaises(MapServiceError):
            maps.find_hospitals(17.385, 78.4867, fetch=fetch)


class TestBestRoute(unittest.TestCase):
    def test_picks_fastest_drive_not_nearest(self):
        # The nearer hospital takes longer to drive to (say, across a river).
        result = maps.best_hospital_route(17.385, 78.4867, fetch=fake_fetch({17.390: 600, 17.420: 300}))
        self.assertEqual(result["best"]["name"], "Far Hospital")
        self.assertEqual(len(result["compared"]), 2)

    def test_route_shape(self):
        best = maps.best_hospital_route(17.385, 78.4867, fetch=fake_fetch({17.390: 120, 17.420: 300}))["best"]
        self.assertEqual(best["line"][0], [17.38, 78.48])             # flipped to [lat, lon]
        self.assertEqual(best["steps"][0]["text"], "Start on MG Road")
        self.assertEqual(best["steps"][1]["text"], "Turn right onto the road")

    def test_no_hospitals(self):
        def fetch(url, data=None):
            return [] if "nominatim" in url else {"elements": []}
        with self.assertRaises(MapServiceError):
            maps.best_hospital_route(17.385, 78.4867, fetch=fetch)


if __name__ == "__main__":
    unittest.main()
