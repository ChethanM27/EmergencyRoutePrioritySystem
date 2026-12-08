import unittest

from routing.graph import RoadGraph, shortest_path, path_time, PRIORITY_RELIEF
from routing import simulate


def square():
    """
    A -- B
    |    |
    D -- C     all roads 1000 m at 36 km/h (10 m/s) = 100 s free-flowing
    """
    g = RoadGraph()
    for a, b in [("A", "B"), ("B", "C"), ("A", "D"), ("D", "C")]:
        g.add_road(a, b, 1000, 36)
    return g


class TestDijkstra(unittest.TestCase):
    def test_free_flow_time(self):
        self.assertAlmostEqual(square().travel_time("A", "B"), 100)

    def test_finds_fastest_route(self):
        g = square()
        g.set_congestion("A", "B", 3.0)          # top road jammed
        seconds, path = shortest_path(g, "A", "C")
        self.assertEqual(path, ["A", "D", "C"])
        self.assertAlmostEqual(seconds, 200)

    def test_jam_changes_route(self):
        g = square()
        g.set_congestion("A", "D", 3.0)          # now the bottom road is jammed
        self.assertEqual(shortest_path(g, "A", "C")[1], ["A", "B", "C"])

    def test_start_equals_end(self):
        self.assertEqual(shortest_path(square(), "A", "A"), (0.0, ["A"]))

    def test_unreachable(self):
        g = square()
        g.add_road("X", "Y", 100, 36)            # an island
        self.assertEqual(shortest_path(g, "A", "X"), (float("inf"), []))

    def test_roads_are_two_way(self):
        g = square()
        g.set_congestion("A", "B", 2.0)
        self.assertAlmostEqual(g.travel_time("B", "A"), 200)

    def test_matches_brute_force_on_grid(self):
        """Dijkstra's answer equals the best of every simple path on a small grid."""
        g = simulate.build_city(seed=1)
        start, end = (0, 0), (2, 2)
        best = min(path_time(g, p, True) for p in _all_paths(g, start, end, limit=9))
        self.assertAlmostEqual(shortest_path(g, start, end, priority=True)[0], best)


class TestPriority(unittest.TestCase):
    def test_priority_halves_extra_delay(self):
        g = square()
        g.set_congestion("A", "B", 3.0)          # cars: 300 s
        expected = 100 * (1 + 2.0 * (1 - PRIORITY_RELIEF))
        self.assertAlmostEqual(g.travel_time("A", "B", priority=True), expected)

    def test_no_effect_on_clear_roads(self):
        g = square()
        self.assertAlmostEqual(g.travel_time("A", "B", True), g.travel_time("A", "B"))


class TestSimulation(unittest.TestCase):
    def test_rerouting_never_slower(self):
        r = simulate.run(trials=60, seed=11)
        self.assertEqual(r["slower_count"], 0)

    def test_rerouting_saves_time_on_average(self):
        r = simulate.run(trials=60, seed=11)
        self.assertGreater(r["saved_pct"], 0)
        self.assertLess(r["mean_reroute_s"], r["mean_static_s"])

    def test_deterministic_for_a_seed(self):
        self.assertEqual(simulate.run(trials=20, seed=5), simulate.run(trials=20, seed=5))

    def test_jam_hits_the_planned_route(self):
        """Keeping the old plan must be slower than the same plan with no jam."""
        city = simulate.build_city(seed=2)
        start, end = (0, 0), (11, 11)
        plan = shortest_path(city, start, end, priority=True)[1]
        no_jam = path_time(simulate.build_city(seed=2), plan, True)
        with_jam = simulate.drive(simulate.build_city(seed=2), start, end, plan, reroute=False)
        self.assertGreater(with_jam, no_jam)


def _all_paths(g, start, end, limit):
    """Every simple path from start to end with at most `limit` roads (test helper)."""
    stack = [[start]]
    while stack:
        path = stack.pop()
        if path[-1] == end:
            yield path
            continue
        if len(path) > limit:
            continue
        for n in g.neighbours(path[-1]):
            if n not in path:
                stack.append(path + [n])


if __name__ == "__main__":
    unittest.main()
