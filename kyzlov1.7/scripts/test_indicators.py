import sys
import os

# allow imports from src
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
# ensure `src` directory is importable
SRC = os.path.join(ROOT, 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from indicators_rsi import RSICalculator, MultiAssetRSI


def test_rsi_small_period():
    # use a small period so the test runs quickly
    period = 3
    calc = RSICalculator(period=period)

    prices = [100.0, 101.0, 102.5, 103.0, 102.0, 104.0]
    results = []
    for p in prices:
        r = calc.update(p)
        results.append(r)

    # we expect None until we have at least `period` deltas (period+1 prices)
    # with period=3 we need 4 prices -> first 3 updates produce None
    none_count = sum(1 for x in results if x is None)
    assert none_count >= 2, f"expected some None entries, got {none_count}"

    # After enough updates we should get an RSIResult
    last_non_none = None
    for x in results[::-1]:
        if x is not None:
            last_non_none = x
            break
    assert last_non_none is not None, "expected an RSIResult eventually"
    assert last_non_none.is_ready
    assert 0.0 <= last_non_none.rsi <= 100.0

    print("RSI small-period test passed")


def test_multi_asset_rsi():
    m = MultiAssetRSI(period=3)
    data = {
        'A': [10, 10.5, 11.0, 11.5],
        'B': [5, 4.8, 4.9, 5.1],
    }
    results = {}
    for asset, series in data.items():
        res = None
        for p in series:
            r = m.update(asset, p)
            if r is not None:
                res = r
        results[asset] = res

    assert results['A'] is not None and results['A'].is_ready
    assert results['B'] is not None and results['B'].is_ready

    print('MultiAssetRSI test passed')


if __name__ == '__main__':
    test_rsi_small_period()
    test_multi_asset_rsi()
    print('All indicator tests passed')
