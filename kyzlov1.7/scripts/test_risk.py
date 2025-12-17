import sys
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from risk import RiskManager, RiskDecision


class DummyQuote:
    def __init__(self, out_amount=None, price_impact_pct=None, raw_response=None):
        self.out_amount = out_amount
        self.price_impact_pct = price_impact_pct
        self.raw_response = raw_response or {}


def test_slippage_trigger():
    cfg = {'per_trade_max_slippage_bps': 50, 'failure_kill_count': 2}
    rm = RiskManager(cfg)

    # Create quote where min_out is significantly lower -> triggers slippage
    q = DummyQuote(out_amount=100.0, raw_response={'otherAmountThreshold': 80.0})
    d1 = rm.pre_trade_check(['A', 'C'], q)
    assert not d1.allowed and 'slippage' in d1.reason

    # second failure should activate kill
    d2 = rm.pre_trade_check(['A', 'C'], q)
    assert not d2.allowed
    assert rm.is_killed()
    assert 'slippage' in rm.state.get('kill_reason')

    print('slippage trigger test passed')


def test_price_impact_trigger():
    cfg = {'max_price_impact_bps': 100, 'failure_kill_count': 1}
    rm = RiskManager(cfg)
    q = DummyQuote(price_impact_pct=0.02)
    d = rm.pre_trade_check(['A', 'C'], q)
    assert not d.allowed and 'price_impact' in d.reason
    assert rm.is_killed()
    print('price impact trigger test passed')


def test_clear_kill():
    cfg = {'per_trade_max_slippage_bps': 10, 'failure_kill_count': 1}
    rm = RiskManager(cfg)
    q = DummyQuote(out_amount=100.0, raw_response={'otherAmountThreshold': 0.0})
    d = rm.pre_trade_check(['A','C'], q)
    assert not d.allowed
    assert rm.is_killed()
    rm.clear_kill()
    assert not rm.is_killed()
    print('clear kill test passed')


if __name__ == '__main__':
    test_slippage_trigger()
    test_price_impact_trigger()
    test_clear_kill()
    print('All risk tests passed')
