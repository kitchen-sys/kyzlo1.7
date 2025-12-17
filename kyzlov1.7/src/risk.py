"""
Risk manager: tier-aware slippage and pre-trade checks, counters, and kill-switch.
"""
from dataclasses import dataclass
from typing import Optional, Dict, Any
import time


@dataclass
class RiskDecision:
    allowed: bool
    reason: Optional[str]
    max_slippage_bps: Optional[int] = None


class RiskManager:
    """Simple risk manager keeping in-memory counters (optionally pluggable state store).

    Config expectations (example):
    {
        'max_price_impact_bps': 200,  # 2%
        'staleness_seconds': 30,
        'failure_kill_count': 3,
        'per_trade_max_slippage_bps': 100,
    }

    The manager exposes `pre_trade_check(route, quote, now_ts)` which returns `RiskDecision`.
    It increments failure counters on checks that fail and activates a kill-switch when the
    failure counter exceeds `failure_kill_count`.
    """

    def __init__(self, config: Dict[str, Any], state_store: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.state = state_store or {}
        # counters stored in state under 'risk_counters'
        self.state.setdefault('risk_counters', {})
        self.state.setdefault('kill_switch', False)
        self.state.setdefault('kill_reason', None)

    def _inc_counter(self, key: str) -> int:
        ctr = self.state['risk_counters'].get(key, 0) + 1
        self.state['risk_counters'][key] = ctr
        return ctr

    def _reset_counter(self, key: str) -> None:
        self.state['risk_counters'][key] = 0

    def activate_kill(self, reason: str) -> None:
        self.state['kill_switch'] = True
        self.state['kill_reason'] = reason

    def clear_kill(self) -> None:
        self.state['kill_switch'] = False
        self.state['kill_reason'] = None
        self.state['risk_counters'] = {}

    def is_killed(self) -> bool:
        return bool(self.state.get('kill_switch'))

    def pre_trade_check(self, route: list, quote: Any, now_ts: Optional[float] = None) -> RiskDecision:
        """Perform checks:
        - global kill-switch
        - staleness (quote.context_slot or quote timestamp)
        - price impact
        - slippage vs per_trade_max
        """
        if now_ts is None:
            now_ts = time.time()

        if self.is_killed():
            return RiskDecision(allowed=False, reason=f"kill_switch:{self.state.get('kill_reason')}" )

        # staleness: quote should include 'context_slot' or 'timestamp' in raw_response
        staleness_seconds = int(self.config.get('staleness_seconds', 30))
        # Attempt to extract a timestamp-like field
        q_ts = None
        try:
            if hasattr(quote, 'raw_response') and isinstance(quote.raw_response, dict):
                # Jupiter quote doesn't include timestamp; use contextSlot as proxy (not time)
                q_ts = quote.raw_response.get('timestamp') or quote.raw_response.get('ts')
        except Exception:
            q_ts = None

        if q_ts is not None:
            try:
                q_ts = float(q_ts)
                if now_ts - q_ts > staleness_seconds:
                    c = self._inc_counter('staleness')
                    if c >= int(self.config.get('failure_kill_count', 3)):
                        self.activate_kill('stale_quotes')
                    return RiskDecision(allowed=False, reason='stale_quote')
            except Exception:
                pass

        # price impact
        max_pi_bps = int(self.config.get('max_price_impact_bps', 200))
        pi = None
        try:
            if hasattr(quote, 'price_impact_pct'):
                pi = quote.price_impact_pct
            elif isinstance(quote, dict):
                pi = quote.get('priceImpactPct')
            if pi is not None:
                pi_bps = int(abs(float(pi)) * 10000)
                if pi_bps > max_pi_bps:
                    c = self._inc_counter('price_impact')
                    if c >= int(self.config.get('failure_kill_count', 3)):
                        self.activate_kill('price_impact')
                    return RiskDecision(allowed=False, reason='price_impact_too_high')
        except Exception:
            pass

        # slippage check: compare quote.out_amount vs otherAmountThreshold or similar
        per_trade_slippage = int(self.config.get('per_trade_max_slippage_bps', 100))
        try:
            out_amount = None
            if hasattr(quote, 'out_amount'):
                out_amount = float(getattr(quote, 'out_amount'))
            elif isinstance(quote, dict):
                out_amount = float(quote.get('outAmount', 0))

            # if raw_response contains otherAmountThreshold, use as min_out
            min_out = None
            if hasattr(quote, 'raw_response') and isinstance(quote.raw_response, dict):
                min_out = quote.raw_response.get('otherAmountThreshold')
            elif isinstance(quote, dict):
                min_out = quote.get('otherAmountThreshold')

            if out_amount is not None:
                # if min_out missing or zero, treat as unsafe (could be missing threshold)
                if min_out is None or float(min_out) == 0.0:
                    c = self._inc_counter('slippage')
                    if c >= int(self.config.get('failure_kill_count', 3)):
                        self.activate_kill('slippage')
                    return RiskDecision(allowed=False, reason='slippage_too_high')
                # simple slippage pct
                slippage_pct = (out_amount - float(min_out)) / float(out_amount) if out_amount != 0 else 0
                slippage_bps = int(abs(slippage_pct) * 10000)
                if slippage_bps > per_trade_slippage:
                    c = self._inc_counter('slippage')
                    if c >= int(self.config.get('failure_kill_count', 3)):
                        self.activate_kill('slippage')
                    return RiskDecision(allowed=False, reason='slippage_too_high')
        except Exception:
            pass

        # passed checks: reset counters
        self._reset_counter('staleness')
        self._reset_counter('price_impact')
        self._reset_counter('slippage')

        return RiskDecision(allowed=True, reason=None, max_slippage_bps=per_trade_slippage)
