"""
A road network and Dijkstra's shortest-path algorithm, where "shortest"
means fastest: each road's cost is the time to drive it right now.

    time = (length / speed) * slowdown

slowdown is the road's congestion (1.0 = free-flowing, 3.0 = three times
slower). An ambulance with siren priority does not sit in traffic like a
car does: other vehicles pull aside, so it only suffers part of the extra
delay. PRIORITY_RELIEF says how much of that extra delay it avoids.
"""

import heapq

# Share of congestion delay an emergency vehicle avoids. 0.5 means a road that
# is 3x slower for cars is 2x slower for the ambulance. A judgement call, kept
# in one named constant so it is easy to question and change.
PRIORITY_RELIEF = 0.5


class RoadGraph:
    """Undirected road network. Nodes are any hashable ids (e.g. (row, col))."""

    def __init__(self):
        self.roads = {}          # node -> {neighbour: road dict}

    def add_road(self, a, b, length_m, speed_kmph, congestion=1.0):
        # Both directions share ONE dict, so a jam affects traffic both ways.
        road = {"length_m": length_m, "speed_kmph": speed_kmph, "congestion": congestion}
        self.roads.setdefault(a, {})[b] = road
        self.roads.setdefault(b, {})[a] = road

    def set_congestion(self, a, b, congestion):
        self.roads[a][b]["congestion"] = congestion

    def neighbours(self, node):
        return self.roads.get(node, {}).keys()

    def travel_time(self, a, b, priority=False):
        """Seconds to drive from a to b given current traffic."""
        road = self.roads[a][b]
        free_flow = road["length_m"] / (road["speed_kmph"] / 3.6)   # km/h -> m/s
        slowdown = road["congestion"]
        if priority:
            slowdown = 1 + (slowdown - 1) * (1 - PRIORITY_RELIEF)
        return free_flow * slowdown


def shortest_path(graph, start, end, priority=False):
    """
    Dijkstra's algorithm. Returns (seconds, [start, ..., end]), or
    (inf, []) if end cannot be reached.

    The priority queue always pops the node with the smallest known time
    from the start. Because every road time is positive, the first time we
    pop `end`, no other route can be faster.
    """
    queue = [(0.0, start)]
    best = {start: 0.0}          # fastest known time to each node
    came_from = {}               # node -> previous node on that fastest route

    while queue:
        time, node = heapq.heappop(queue)
        if node == end:
            return time, _rebuild(came_from, start, end)
        if time > best.get(node, float("inf")):
            continue             # an outdated queue entry; a faster one was already handled
        for nxt in graph.neighbours(node):
            t = time + graph.travel_time(node, nxt, priority)
            if t < best.get(nxt, float("inf")):
                best[nxt] = t
                came_from[nxt] = node
                heapq.heappush(queue, (t, nxt))

    return float("inf"), []


def _rebuild(came_from, start, end):
    """Walk came_from backwards from end to start to recover the route."""
    path = [end]
    while path[-1] != start:
        path.append(came_from[path[-1]])
    return path[::-1]


def path_time(graph, path, priority=False):
    """Total seconds to drive a given path under current traffic."""
    return sum(graph.travel_time(a, b, priority) for a, b in zip(path, path[1:]))
