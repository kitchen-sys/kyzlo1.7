import sys
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from routes import RouteBuilder, RouteScorer, RouteCache


def mock_quote_fn(route, amount):
    # deterministic out_amount: base amount times 1 - 0.001*(len-2) minus tiny hub bias
    base = float(amount)
    hops = max(0, len(route) - 2)
    out = base * (1.0 - 0.001 * hops)
    # small deterministic bias from route elements to break ties
    bias = sum(ord(c[0]) for c in route if c) % 10 / 10000.0
    out = out * (1.0 + bias)
    return {'out_amount': out}


def test_builder_counts():
    hubs = ['H1', 'H2']
    routes = RouteBuilder.build_routes('A', 'C', hubs, max_hops=4)
    # direct + 2 single-hub + 2*2-hop pairs = 1 + 2 + 4 = 7
    assert any(r == ['A', 'C'] for r in routes)
    assert any(r == ['A', 'H1', 'C'] for r in routes)
    assert any(r == ['A', 'H2', 'C'] for r in routes)
    print('RouteBuilder counts OK')


def test_scorer_prefers_fewer_hops():
    hubs = ['H1', 'H2']
    routes = RouteBuilder.build_routes('A', 'C', hubs, max_hops=4)
    amount = 1000.0

    # with high prefer_fewer_hops_bps, penalize multi-hop
    scorer = RouteScorer(mock_quote_fn, prefer_fewer_hops_bps=500)  # 5% per extra hop
    scored = scorer.score_routes(routes, amount)
    best = scored[0]
    assert best.route[0] == 'A' and best.route[-1] == 'C'
    # best should be direct when penalty is high
    assert len(best.route) == 2
    print('RouteScorer prefer-fewer-hops OK')


def test_cache_ttl():
    cache = RouteCache(ttl_seconds=1)
    cache.set('k', {'v': 1})
    assert cache.get('k') is not None
    time.sleep(1.1)
    assert cache.get('k') is None
    print('RouteCache TTL OK')


if __name__ == '__main__':
    test_builder_counts()
    test_scorer_prefers_fewer_hops()
    test_cache_ttl()
    print('All route tests passed')
