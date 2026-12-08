import unittest
from unittest import mock

import app as app_module
from services.maps import MapServiceError


class TestApp(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def test_page_loads(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Emergency Routing", r.data)

    def test_rejects_bad_coordinates(self):
        for body in [{}, {"lat": "x", "lon": 78}, {"lat": 95, "lon": 78}, {"lat": 17, "lon": 200}]:
            with self.subTest(body=body):
                self.assertEqual(self.client.post("/api/route", json=body).status_code, 400)

    def test_returns_route(self):
        fake = {"best": {"name": "Test Hospital"}, "compared": []}
        with mock.patch.object(app_module, "best_hospital_route", return_value=fake) as m:
            r = self.client.post("/api/route", json={"lat": 17.385, "lon": 78.4867})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["best"]["name"], "Test Hospital")
        m.assert_called_once_with(17.385, 78.4867)

    def test_upstream_failure_is_502(self):
        with mock.patch.object(app_module, "best_hospital_route", side_effect=MapServiceError("down")):
            r = self.client.post("/api/route", json={"lat": 17.385, "lon": 78.4867})
        self.assertEqual(r.status_code, 502)
        self.assertIn("down", r.get_json()["error"])

    def test_simulation_endpoint(self):
        r = self.client.get("/api/simulation")
        self.assertEqual(r.status_code, 200)
        self.assertGreater(r.get_json()["saved_pct"], 0)


if __name__ == "__main__":
    unittest.main()
