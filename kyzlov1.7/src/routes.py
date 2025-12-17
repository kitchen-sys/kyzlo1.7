"""
Routing utilities: RouteBuilder, RouteScorer, RouteCache

Route format: list of mint strings, e.g. ['A','B','C']
"""
from dataclasses import dataclass
from typing import List, Callable, Any, Dict, Optional, Tuple
import time


class RouteBuilder:
    @staticmethod
    def build_routes(src: str, dst: str, routing_hubs: List[str], max_hops: int = 3) -> List[List[str]]:
        """Deterministic route generator.

        - direct: [src, dst]
        - 2-hop: [src, hub, dst] for each hub in routing_hubs
        - 3-hop: [src, h1, h2, dst] for ordered pairs of hubs (h1 != h2)

        `max_hops` counts nodes in route; e.g., max_hops=3 allows up to 3 intermediate nodes? For simplicity
        we interpret max_hops as max route length (including src and dst). Default 3 -> up to 3 nodes (1-hop)
        but we will support 2- and 3-hop paths by generating lengths 2..4 and then slicing by max_hops.
        """
        routes: List[List[str]] = []
        # direct
        routes.append([src, dst])

        # 2-hop (one intermediate)
        for h in routing_hubs:
            if h == src or h == dst:
                continue
            routes.append([src, h, dst])

        # 3-hop (two intermediates)
        for i, h1 in enumerate(routing_hubs):
            if h1 == src or h1 == dst:
                continue
            for h2 in routing_hubs[i+1:]:
                if h2 == src or h2 == dst or h2 == h1:
                    continue
                routes.append([src, h1, h2, dst])
                routes.append([src, h2, h1, dst])

        # filter by max_hops (route length)
        if max_hops is not None:
            filtered = [r for r in routes if len(r) <= max_hops]
            return filtered
        return routes


@dataclass
class RouteScore:
    route: List[str]
    out_amount: float
    score: float


class RouteScorer:
    def __init__(self, quote_fn: Callable[[List[str], float], Dict[str, Any]], prefer_fewer_hops_bps: int = 0):
        """quote_fn(route, amount) -> dict with at least 'out_amount' key (numeric)

        `prefer_fewer_hops_bps` is basis points of penalty per extra hop (100 bps == 1%).
        """
        self.quote_fn = quote_fn
        self.prefer_fewer_hops_bps = int(prefer_fewer_hops_bps)

    def score_routes(self, routes: List[List[str]], amount: float) -> List[RouteScore]:
        scored: List[RouteScore] = []
        for r in routes:
            try:
                q = self.quote_fn(r, amount)
                out_amount = float(q.get('out_amount', 0.0))
            except Exception:
                out_amount = 0.0

            # compute penalty for extra hops beyond direct (len=2)
            extra_hops = max(0, len(r) - 2)
            penalty = out_amount * (self.prefer_fewer_hops_bps / 10000.0) * extra_hops
            score = out_amount - penalty
            scored.append(RouteScore(route=r, out_amount=out_amount, score=score))

        # sort descending by score, tie-break by fewer hops then lexicographic route
        scored.sort(key=lambda x: (-x.score, len(x.route), x.route))
        return scored


class RouteCache:
    def __init__(self, ttl_seconds: int = 5):
        self._ttl = float(ttl_seconds)
        self._store: Dict[str, Tuple[float, Any]] = {}

    def _now(self) -> float:
        return time.time()

    def get(self, key: str) -> Optional[Any]:
        v = self._store.get(key)
        if not v:
            return None
        ts, val = v
        if self._now() - ts > self._ttl:
            # expired
            del self._store[key]
            return None
        return val

    def set(self, key: str, value: Any):
        self._store[key] = (self._now(), value)

    def invalidate(self, key: str):
        if key in self._store:
            del self._store[key]

    def clear(self):
        self._store.clear()
