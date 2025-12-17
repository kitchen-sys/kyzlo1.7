import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from execution import DryRunExecutor, TradingInterface


def mock_quote_fn(route, amount):
    # deterministic: out = amount * 0.99 for each extra hop penalty
    hops = max(0, len(route) - 2)
    out = float(amount) * (1.0 - 0.001 * hops)
    return {'out_amount': out}


def test_dryrun_buy():
    executor = DryRunExecutor(mock_quote_fn)
    token_map = {
        'A': {'mint': 'A_mint', 'decimals': 6},
        'C': {'mint': 'C_mint', 'decimals': 6},
    }
    ti = TradingInterface(executor, token_map)
    sim = ti.buy('A', 'C', 10.0)
    assert sim.in_amount == 10.0
    assert hasattr(sim, 'out_amount')
    assert sim.route == ['A_mint', 'C_mint']
    print('DryRun buy test passed')


def test_sell_all():
    executor = DryRunExecutor(mock_quote_fn)
    token_map = {
        'A': {'mint': 'A_mint', 'decimals': 6},
        'C': {'mint': 'C_mint', 'decimals': 6},
    }
    ti = TradingInterface(executor, token_map)
    sim = ti.sell_all('A', 'C', 5.5)
    assert sim.in_amount == 5.5
    print('sell_all test passed')


if __name__ == '__main__':
    test_dryrun_buy()
    test_sell_all()
    print('All execution tests passed')
