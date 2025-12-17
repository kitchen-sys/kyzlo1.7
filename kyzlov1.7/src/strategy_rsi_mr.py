"""
RSI Mean Reversion Strategy implementation.

Follows BUILD_PLAN settings:
- RSI period: from config (default 21)
- Warmup ticks: 3 * rsi_period
- Entry when RSI <= entry_rsi
- Exit: TP1 (tp1_pct), TP2 (tp2_pct), or time_stop_seconds

This module exposes `RSIMeanReversionStrategy` and `StrategyDecision`.
"""
from dataclasses import dataclass
from typing import Optional, Dict, Any
import time


@dataclass
class StrategyDecision:
    action: str  # 'enter' | 'exit' | 'hold'
    size_pct: Optional[float] = None
    tp1_price: Optional[float] = None
    tp2_price: Optional[float] = None
    time_stop_seconds: Optional[int] = None
    reason: Optional[str] = None


class RSIMeanReversionStrategy:
    def __init__(self, settings: Dict[str, Any], token_config: Optional[Dict[str, Any]] = None):
        self.settings = settings or {}
        self.token_config = token_config or {}
        self.rsi_period = int(self.settings.get('indicator', {}).get('rsi_period', 21))
        self.warmup_ticks = int(self.settings.get('indicator', {}).get('warmup_ticks', self.rsi_period * 3))
        self.entry_rsi = float(self.settings.get('entry', {}).get('entry_rsi', 28))
        self.max_open_positions = int(self.settings.get('entry', {}).get('max_open_positions', 1))
        self.min_expected_edge_bps = int(self.settings.get('entry', {}).get('min_expected_edge_bps', 8))
        self.tp1_pct = float(self.settings.get('exit', {}).get('tp1_pct', 0.002))
        self.tp2_pct = float(self.settings.get('exit', {}).get('tp2_pct', 0.003))
        self.tp1_window_seconds = int(self.settings.get('exit', {}).get('tp1_window_seconds', 1800))
        self.time_stop_seconds = int(self.settings.get('exit', {}).get('time_stop_seconds', 3600))

    def evaluate(self, symbol: str, rsi_result: Optional[Any], price: float, state: Dict[str, Any], now_ts: Optional[float] = None) -> StrategyDecision:
        """Decide whether to enter, exit, or hold.

        Args:
            symbol: asset symbol
            rsi_result: object with attributes `rsi` and `is_ready` (from RSICalculator)
            price: current price (float)
            state: bot state dict-like with keys: 'position' containing position info
            now_ts: current timestamp

        Returns:
            StrategyDecision
        """
        if now_ts is None:
            now_ts = time.time()

        # if kill switch active in state, do nothing
        if state.get('kill_switch'):
            return StrategyDecision(action='hold', reason='kill_switch')

        position = state.get('position', {})
        in_position = bool(position.get('in_position'))

        # ENTRY logic
        if not in_position:
            # require RSI ready and warmup
            if rsi_result is None or not getattr(rsi_result, 'is_ready', False):
                return StrategyDecision(action='hold', reason='rsi_not_ready')

            # For warmup, check tick_count if present in state.rsi_streams
            rsi_stream = state.get('rsi_streams', {}).get(symbol, {})
            tick_count = int(rsi_stream.get('tick_count', 0))
            if tick_count < self.warmup_ticks:
                return StrategyDecision(action='hold', reason='warmup')

            rsi_val = float(getattr(rsi_result, 'rsi', 100.0))
            if rsi_val <= self.entry_rsi:
                # size calc: use simple fraction (1 / max_open_positions) capped at 10%
                size_pct = min(0.1, 1.0 / max(1, self.max_open_positions))
                tp1_price = price * (1.0 + self.tp1_pct)
                tp2_price = price * (1.0 + self.tp2_pct)
                return StrategyDecision(action='enter', size_pct=size_pct, tp1_price=tp1_price, tp2_price=tp2_price, time_stop_seconds=self.time_stop_seconds, reason='rsi_entry')

            return StrategyDecision(action='hold', reason='rsi_not_low_enough')

        # EXIT logic when in position
        entry_time = float(position.get('entry_time', 0) or 0)
        entry_price = float(position.get('entry_price', 0) or 0)

        # time stop
        if entry_time and now_ts - entry_time >= self.time_stop_seconds:
            return StrategyDecision(action='exit', reason='time_stop')

        # TP1 and TP2
        if entry_price and self.tp1_pct:
            if price >= entry_price * (1.0 + self.tp2_pct):
                return StrategyDecision(action='exit', reason='tp2')
            if price >= entry_price * (1.0 + self.tp1_pct):
                # if within tp1 window, take partial/exit
                if now_ts - entry_time <= self.tp1_window_seconds:
                    return StrategyDecision(action='exit', reason='tp1')

        # Otherwise hold
        return StrategyDecision(action='hold')
