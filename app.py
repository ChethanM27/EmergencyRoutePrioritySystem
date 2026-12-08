"""
Flask app: a map page and two JSON endpoints.

    GET  /                 the map (templates/index.html)
    POST /api/route        {"lat": .., "lon": ..} -> fastest hospital + route
    GET  /api/simulation   the rerouting simulation result (computed once)

    python app.py          # http://localhost:5000
"""

import os

from flask import Flask, jsonify, render_template, request

from routing.simulate import run as run_simulation
from services.maps import MapServiceError, best_hospital_route

app = Flask(__name__)
_simulation_cache = {}


def _coordinate(data, key, low, high):
    """Read a number from the request body and check it is a real coordinate."""
    try:
        value = float(data.get(key))
    except (TypeError, ValueError):
        return None
    return value if low <= value <= high else None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/route", methods=["POST"])
def api_route():
    data = request.get_json(silent=True) or {}
    lat = _coordinate(data, "lat", -90, 90)
    lon = _coordinate(data, "lon", -180, 180)
    if lat is None or lon is None:
        return jsonify({"error": "lat and lon must be valid coordinates"}), 400
    try:
        return jsonify(best_hospital_route(lat, lon))
    except MapServiceError as e:
        # 502 = an upstream service failed, not a bug in this app.
        return jsonify({"error": str(e)}), 502


@app.route("/api/simulation")
def api_simulation():
    if "result" not in _simulation_cache:            # ~1 s, so run it once per process
        _simulation_cache["result"] = run_simulation(trials=300)
    return jsonify(_simulation_cache["result"])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
