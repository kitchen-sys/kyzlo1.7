"""
Mean Reversion Strategy for ASIA session (22:00-07:00 NY time).

Conservative overnight strategy with:
- Entry: Price deviation from rolling mean
- Confirmation: Price reversing toward mean
- Exit: TP1/TP2 profit targets or time stop
- Safety: Max 3 plays per session, forced-loss tracking
"""
from typing import Optional, Any, Dict, List
import time
from strategy_base import BaseStrategy, StrategyDecision


class MeanReversionStrategy(BaseStrategy):
    """
    Mean reversion strategy for conservative overnight trading.
    
    Entry Logic:
    - Calculate rolling average over lookback_ticks
    - Enter when price deviates >= min_deviation_bps from mean
    - Require confirm_reversion_ticks showing price moving back toward mean
    
    Exit Logic:
    - TP1: profit_targets_pct[0] within tp1_window_seconds
    - TP2: profit_targets_pct[1] anytime
    - Time stop: time_stop_seconds (marked as forced exit)
    
    Session Limits:
    - Max plays per session (default 3)
    - Respects buys_disabled flag
    """
    
    def __init__(self, profile_config: Dict[str, Any]):
        super().__init__(profile_config)
        
        # Mean reversion specific settings
        mr_config = self.entry_config.get('mr', {})
        self.lookback_ticks = int(mr_config.get('lookback_ticks', 36))
        self.min_deviation_bps = int(mr_config.get('min_deviation_bps', 45))
        self.confirm_reversion_ticks = int(mr_config.get('confirm_reversion_ticks', 2))
        
        # Position sizing
        position_size = self.entry_config.get('position_size', {})
        self.size_multiplier = float(position_size.get('size_multiplier', 0.6))
        
        # Session limits
        self.max_plays_per_session = int(self.entry_config.get('max_plays_per_session', 3))
        
        # Exit settings
        self.profit_targets_pct = self.exit_config.get('profit_targets_pct', [0.0015, 0.0022])
        self.tp1_window_seconds = int(self.exit_config.get('tp1_window_seconds', 2400))
        self.time_stop_seconds = int(self.exit_config.get('time_stop_seconds', 4800))
        
        # Track recent prices for mean calculation
        self.price_history: Dict[str, List[float]] = {}
    
    def get_warmup_ticks(self) -> int:
        """Return required warmup ticks."""
        return self.warmup_ticks
    
    def _update_price_history(self, symbol: str, price: float) -> None:
        """Update rolling price history for mean calculation."""
        if symbol not in self.price_history:
            self.price_history[symbol] = []
        
        self.price_history[symbol].append(price)
        
        # Keep only lookback_ticks + buffer
        max_history = self.lookback_ticks + 10
        if len(self.price_history[symbol]) > max_history:
            self.price_history[symbol] = self.price_history[symbol][-max_history:]
    
    def _calculate_mean_price(self, symbol: str) -> Optional[float]:
        """Calculate rolling average over lookback period."""
        if symbol not in self.price_history:
            return None
        
        history = self.price_history[symbol]
        if len(history) < self.lookback_ticks:
            return None
        
        # Use last lookback_ticks prices
        recent = history[-self.lookback_ticks:]
        return sum(recent) / len(recent)
    
    def _is_reverting_to_mean(self, symbol: str, current_price: float, mean_price: float) -> bool:
        """
        Check if price is moving back toward mean.
        
        Requires confirm_reversion_ticks consecutive prices moving toward mean.
        """
        if symbol not in self.price_history:
            return False
        
        history = self.price_history[symbol]
        if len(history) < self.confirm_reversion_ticks + 1:
            return False
        
        # Check last N ticks (not including current)
        check_ticks = history[-(self.confirm_reversion_ticks + 1):-1]
        
        # Determine if we're above or below mean
        if current_price > mean_price:
            # Price is above mean, should be decreasing (reverting down)
            for i in range(len(check_ticks) - 1):
                if check_ticks[i+1] >= check_ticks[i]:
                    return False  # Not decreasing
            return True
        else:
            # Price is below mean, should be increasing (reverting up)
            for i in range(len(check_ticks) - 1):
                if check_ticks[i+1] <= check_ticks[i]:
                    return False  # Not increasing
            return True
    
    def _evaluate_entry(
        self, 
        symbol: str, 
        price: float, 
        state: Dict[str, Any]
    ) -> StrategyDecision:
        """Evaluate entry conditions."""
        session = self._get_session_state(state)
        
        # Check kill switch
        if self._check_kill_switch(state):
            return StrategyDecision(action='hold', reason='kill_switch')
        
        # Check buys disabled
        if self._check_buys_disabled(state):
            return StrategyDecision(action='hold', reason='buys_disabled')
        
        # Check if already in position for this symbol
        if self._in_position_for_symbol(symbol, state):
            return StrategyDecision(action='hold', reason=f'already_in_{symbol}')
        
        # Check max total positions
        open_positions = self._count_open_positions(state)
        if open_positions >= self.max_open_positions:
            return StrategyDecision(
                action='hold',
                reason=f'max_positions_{open_positions}/{self.max_open_positions}'
            )
        
        # Check max plays limit
        plays_taken = session.get('plays_taken', 0)
        if plays_taken >= self.max_plays_per_session:
            return StrategyDecision(
                action='hold', 
                reason=f'max_plays_reached_{plays_taken}/{self.max_plays_per_session}'
            )
        
        # Calculate mean price
        mean_price = self._calculate_mean_price(symbol)
        if mean_price is None:
            return StrategyDecision(action='hold', reason='insufficient_price_history')
        
        # Calculate deviation
        deviation = abs(price - mean_price)
        deviation_bps = (deviation / mean_price) * 10000
        
        if deviation_bps < self.min_deviation_bps:
            return StrategyDecision(
                action='hold', 
                reason=f'deviation_too_small_{deviation_bps:.1f}<{self.min_deviation_bps}'
            )
        
        # Check reversion confirmation
        if not self._is_reverting_to_mean(symbol, price, mean_price):
            return StrategyDecision(
                action='hold',
                reason='no_reversion_confirmation'
            )
        
        # Entry conditions met
        base_size = 1.0 / max(1, self.max_open_positions)
        size_pct = base_size * self.size_multiplier
        
        # Apply tier-based sizing
        size_pct = self._apply_tier_sizing(size_pct, symbol)
        
        # Calculate target prices
        tp1_price = price * (1.0 + self.profit_targets_pct[0])
        tp2_price = price * (1.0 + self.profit_targets_pct[1]) if len(self.profit_targets_pct) > 1 else None
        
        return StrategyDecision(
            action='enter',
            size_pct=size_pct,
            reason=f'mean_reversion_dev_{deviation_bps:.1f}bps',
            tp1_price=tp1_price,
            tp2_price=tp2_price,
            time_stop_seconds=self.time_stop_seconds
        )
    
    def _evaluate_exit(
        self,
        symbol: str,
        price: float, 
        state: Dict[str, Any], 
        now_ts: float
    ) -> StrategyDecision:
        """Evaluate exit conditions."""
        position = self._get_position_for_symbol(symbol, state)
        
        entry_time = position.get('entry_time')
        entry_price = position.get('entry_price')
        
        if not entry_time or not entry_price:
            # Missing position data, force exit
            return StrategyDecision(
                action='exit',
                reason='missing_position_data',
                is_forced_exit=True
            )
        
        age_seconds = now_ts - entry_time
        
        # Time stop (forced exit)
        if age_seconds >= self.time_stop_seconds:
            return StrategyDecision(
                action='exit',
                reason='time_stop_forced',
                is_forced_exit=True
            )
        
        # Calculate profit
        pnl_pct = (price - entry_price) / entry_price
        
        # TP2 (anytime)
        if len(self.profit_targets_pct) > 1:
            if pnl_pct >= self.profit_targets_pct[1]:
                return StrategyDecision(
                    action='exit',
                    reason=f'tp2_hit_{pnl_pct*100:.2f}%'
                )
        
        # TP1 (within window)
        if age_seconds <= self.tp1_window_seconds:
            if pnl_pct >= self.profit_targets_pct[0]:
                return StrategyDecision(
                    action='exit',
                    reason=f'tp1_hit_{pnl_pct*100:.2f}%'
                )
        
        # Hold
        return StrategyDecision(action='hold')
    
    def evaluate(
        self, 
        symbol: str, 
        rsi_result: Optional[Any], 
        price: float, 
        state: Dict[str, Any], 
        now_ts: Optional[float] = None
    ) -> StrategyDecision:
        """
        Evaluate mean reversion strategy.
        
        Args:
            symbol: Asset symbol
            rsi_result: RSI result (not used in MR strategy, kept for interface)
            price: Current price
            state: Bot state
            now_ts: Current timestamp
        
        Returns:
            StrategyDecision
        """
        if now_ts is None:
            now_ts = time.time()
        
        # Update price history
        self._update_price_history(symbol, price)
        
        # Check if in position for this symbol
        if self._in_position_for_symbol(symbol, state):
            return self._evaluate_exit(symbol, price, state, now_ts)
        else:
            return self._evaluate_entry(symbol, price, state)
