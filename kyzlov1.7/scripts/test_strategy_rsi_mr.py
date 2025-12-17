import sys
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from indicators_rsi import RSICalculator
from strategy_rsi_mr import RSIMeanReversionStrategy


def build_settings():
    return {
        'indicator': {'rsi_period': 3, 'warmup_ticks': 9},
        'entry': {'entry_rsi': 50, 'max_open_positions': 1, 'min_expected_edge_bps': 8},
        'exit': {'tp1_window_seconds': 60, 'tp1_pct': 0.01, 'tp2_pct': 0.02, 'time_stop_seconds': 120}
    }


def test_entry_and_exit():
    settings = build_settings()
    strat = RSIMeanReversionStrategy(settings)

    symbol = 'TEST'
    calc = RSICalculator(period=3)
    prices = [100.0, 99.0, 98.0, 97.0, 98.5, 99.5, 101.5]

    state = {'rsi_streams': {symbol: {'tick_count': 9}}, 'position': {}, 'kill_switch': False}

    decision = None
    entry_price = None
    entry_time = None
    for p in prices:
        r = calc.update(p)
        if r is not None:
            # evaluate
            now_ts = time.time()
            d = strat.evaluate(symbol, r, p, state, now_ts)
            if d.action == 'enter':
                decision = d
                entry_price = p
                entry_time = now_ts
                # simulate entering position
                state['position'] = {'in_position': True, 'entry_time': entry_time, 'entry_price': entry_price}
                break
    assert decision is not None and decision.action == 'enter'

    # Simulate price moving up to trigger tp1 and then tp2
    p_after = entry_price * (1.0 + settings['exit']['tp1_pct'] + 0.001)
    r_after = calc.update(p_after)
    d2 = strat.evaluate(symbol, r_after, p_after, state, entry_time + 10)
    assert d2.action == 'exit' and 'tp' in (d2.reason or '')

    print('Strategy entry/exit test passed')


if __name__ == '__main__':
    test_entry_and_exit()
    print('All strategy tests passed')
