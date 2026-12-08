# Emergency Vehicle Routing

Click a point on a real map and the app finds the hospital an ambulance can
reach **fastest by road**, not just the nearest in a straight line. It shows the
route, compares the candidates and reads directions aloud. A simulation
measures how much **rerouting around a jam** saves.

## Result

`python -m routing.simulate`: 500 trips in a 12×12 grid city with random
traffic; a jam appears on the planned route after 2 blocks.

| strategy | average trip |
|---|---|
| keep the route planned at the start | 5.78 min |
| re-run Dijkstra at every junction | 4.85 min |

**16.1% less travel time** (16.7% with another seed). 98% of trips were faster
and none were slower.

## How it works

| part | what it does |
|---|---|
| `routing/graph.py` | Road graph + Dijkstra, where cost is time: length ÷ speed × congestion. An ambulance with siren priority avoids half of a jam's extra delay (`PRIORITY_RELIEF`, a stated assumption). |
| `routing/simulate.py` | The rerouting experiment above. Both strategies drive identical copies of the same city and jam. |
| `services/maps.py` | Real map: hospitals from OpenStreetMap (Nominatim, with Overpass as backup), driving routes from OSRM. Compares the 3 nearest hospitals by real drive time. |
| `app.py`, `templates/index.html` | Flask API + Leaflet map; voice directions use the browser's speech API. |

Real-map mode uses OSRM's road routing (a sped-up Dijkstra on the real road
network). My own Dijkstra and traffic model live in the simulation, where they
can be tested and measured. No API keys are needed.

## Run

```
pip install -r requirements.txt
python app.py                  # http://localhost:5000
python -m unittest -v          # 26 tests, all offline
python -m routing.simulate
```

## Limits

- Simulation traffic is synthetic; real-map routes use OSRM's free-flow
  travel times, not live traffic.
- Uses free public OpenStreetMap services, which can be slow or busy.
- Any place tagged "hospital" counts, including specialist ones.

`docs/research/` holds the original write-up; `docs/old-prototype/` holds the
earlier prototype code and screenshots.
