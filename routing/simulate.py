"""
Does rerouting actually help an ambulance? A simulation that measures it.

Each trial:
  1. Build a grid city: 200 m blocks, a faster arterial road every 4th
     street, and random everyday traffic on every road.
  2. Pick a start and an end far apart; plan the fastest route (Dijkstra).
  3. After the ambulance has driven JAM_AFTER blocks, a jam appears on the
     next JAM_LENGTH roads of its planned route (a crash, a procession).
  4. Drive to the end two ways, in two identical copies of that city:
       static   - keep following the route planned at the start
       reroute  - at every intersection, re-run Dijkstra on current traffic

Both strategies see exactly the same city and the same jam, so any
difference in travel time comes from the strategy alone.

    python -m routing.simulate              # 500 trials
    python -m routing.simulate --trials 2000 --seed 3
"""

import argparse
import random

from .graph import RoadGraph, shortest_path

GRID = 12                 # 12 x 12 intersections
BLOCK_M = 200             # metres between intersections
ARTERIAL_EVERY = 4        # every 4th street is a main road
SPEED_LOCAL, SPEED_ARTERIAL = 30, 50     # km/h
JAM_AFTER = 2             # blocks driven before the jam appears
JAM_LENGTH = 3            # how many roads ahead the jam covers
JAM_LEVEL = 6.0           # jammed roads are 6x slower for normal traffic
MIN_TRIP_BLOCKS = 10      # start and end at least this far apart (grid distance)


def build_city(seed):
    """Grid city with random everyday congestion between 1.0x and 2.0x."""
    rng = random.Random(seed)
    city = RoadGraph()
    for r in range(GRID):
        for c in range(GRID):
            if c + 1 < GRID:     # road going east
                speed = SPEED_ARTERIAL if r % ARTERIAL_EVERY == 0 else SPEED_LOCAL
                city.add_road((r, c), (r, c + 1), BLOCK_M, speed, rng.uniform(1.0, 2.0))
            if r + 1 < GRID:     # road going south
                speed = SPEED_ARTERIAL if c % ARTERIAL_EVERY == 0 else SPEED_LOCAL
                city.add_road((r, c), (r + 1, c), BLOCK_M, speed, rng.uniform(1.0, 2.0))
    return city


def pick_trip(rng):
    while True:
        a = (rng.randrange(GRID), rng.randrange(GRID))
        b = (rng.randrange(GRID), rng.randrange(GRID))
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) >= MIN_TRIP_BLOCKS:
            return a, b


def drive(city, start, end, plan, reroute):
    """
    Drive from start to end, one block at a time, and return total seconds.
    The jam is placed on `plan` (the route planned at the start) once the
    vehicle has driven JAM_AFTER blocks.
    """
    node, blocks, total = start, 0, 0.0
    while node != end:
        if blocks == JAM_AFTER:
            ahead = plan[JAM_AFTER + 1: JAM_AFTER + 2 + JAM_LENGTH]
            for a, b in zip(ahead, ahead[1:]):
                city.set_congestion(a, b, JAM_LEVEL)
        if reroute:
            nxt = shortest_path(city, node, end, priority=True)[1][1]
        else:
            nxt = plan[plan.index(node) + 1]
        total += city.travel_time(node, nxt, priority=True)
        node, blocks = nxt, blocks + 1
    return total


def run(trials=500, seed=7):
    rng = random.Random(seed)
    static_times, reroute_times = [], []
    for i in range(trials):
        city_seed = rng.randrange(10**9)
        start, end = pick_trip(rng)
        plan = shortest_path(build_city(city_seed), start, end, priority=True)[1]
        # Fresh, identical copies of the city so the jam in one run
        # cannot leak into the other.
        static_times.append(drive(build_city(city_seed), start, end, plan, reroute=False))
        reroute_times.append(drive(build_city(city_seed), start, end, plan, reroute=True))

    mean_static = sum(static_times) / trials
    mean_reroute = sum(reroute_times) / trials
    return {
        "trials": trials,
        "mean_static_s": mean_static,
        "mean_reroute_s": mean_reroute,
        "saved_pct": 100 * (mean_static - mean_reroute) / mean_static,
        "faster_share": sum(r < s - 1e-9 for s, r in zip(static_times, reroute_times)) / trials,
        "slower_count": sum(r > s + 1e-9 for s, r in zip(static_times, reroute_times)),
        "max_saved_s": max(s - r for s, r in zip(static_times, reroute_times)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=500)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    r = run(args.trials, args.seed)
    print(f"\n  {r['trials']} trips, a jam appears on the planned route after {JAM_AFTER} blocks\n")
    print(f"  keep the original route    {r['mean_static_s'] / 60:6.2f} min average")
    print(f"  reroute at every junction  {r['mean_reroute_s'] / 60:6.2f} min average")
    print(f"  time saved                 {r['saved_pct']:6.1f} %")
    print(f"  trips made faster          {r['faster_share']:6.0%}")
    print(f"  trips made slower          {r['slower_count']:6d}")
    print(f"  biggest single saving      {r['max_saved_s'] / 60:6.2f} min\n")


if __name__ == "__main__":
    main()
