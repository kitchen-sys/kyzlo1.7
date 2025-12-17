"""
RSI Scalp Strategy for USA session (07:00-22:00 NY time).

Fast-paced strategy with:
- Entry: RSI < threshold for consecutive ticks
- Exit: USD profit target or time-based force
- Tracking: USD-based PnL calculations
"""
from typing import Optional, Any, Dict
import time
from strategy_base import BaseStrategy, StrategyDecision


class RSIScalpStrategy(BaseStrategy):
    """
    RSI scalping strategy for daytime trading.
    
    Entry Logic:
    - RSI < entry_rsi_low for consecutive_ticks candles
    - Track consecutive low RSI in session state
    
    Exit Logic:
    - USD profit target: profit_target_usd within profit_window_seconds
    - Hard force: hard_force_sell_seconds (marked as forced exit)
    
    USD PnL Calculation:
    - entry_value_usd = qty * entry_price
    - mark_value_usd = qty * current_price
    - gross_pnl = mark_value_usd - entry_value_usd
    - net_pnl = gross_pnl - fees
    """
    
    def __init__(self, profile_config: Dict[str, Any]):
        super().__init__(profile_config)
        
        # RSI entry settings
        rsi_config = self.entry_config.get('rsi', {})
        self.entry_rsi_low = int(rsi_config.get('entry_rsi_low', 25))
        self.consecutive_ticks = int(rsi_config.get('consecutive_ticks', 2))
        
        # USD-based exit settings
        self.profit_target_usd = float(self.exit_config.get('profit_target_usd', 0.35))
        self.profit_window_seconds = int(self.exit_config.get('profit_window_seconds', 600))
        self.hard_force_sell_seconds = int(self.exit_config.get('hard_force_sell_seconds', 1080))
        
        # Estimated fees (conservative)
        self.estimated_fee_pct = 0.006  # 0.6% total (Jupiter + Solana)
    
    def get_warmup_ticks(self) -> int:
        """Return required warmup ticks."""
        return self.warmup_ticks
    
    def _check_consecutive_low_rsi(
        self,
        symbol: str,
        rsi_result: Optional[Any], 
        state: Dict[str, Any]
    ) -> bool:
        """
        Check if RSI has been below threshold for consecutive ticks.
        
        Updates session.consecutive_low_rsi_candles_{symbol} counter.
        """
        session = self._get_session_state(state)
        counter_key = f'consecutive_low_rsi_candles_{symbol}'
        
        # Get current RSI value
        current_rsi = None
        if rsi_result and hasattr(rsi_result, 'rsi'):
            current_rsi = rsi_result.rsi
        elif isinstance(rsi_result, dict) and 'rsi' in rsi_result:
            current_rsi = rsi_result['rsi']
        
        if current_rsi is None:
            # No RSI data, reset counter
            session[counter_key] = 0
            return False
        
        # Check if below threshold
        if current_rsi < self.entry_rsi_low:
            session[counter_key] = session.get(counter_key, 0) + 1
        else:
            # RSI above threshold, reset counter
            session[counter_key] = 0
        
        # Check if we've met consecutive requirement
        return session[counter_key] >= self.consecutive_ticks
    
    def _calculate_usd_pnl(
        self, 
        entry_price: float, 
        current_price: float, 
        entry_value_usd: float
    ) -> float:
        """
        Calculate net USD PnL.
        
        Args:
            entry_price: Entry price
            current_price: Current price
            entry_value_usd: USD value at entry (qty * entry_price)
        
        Returns:
            Net PnL in USD
        """
        # Calculate quantity from entry value
        qty = entry_value_usd / entry_price
        
        # Current value
        mark_value_usd = qty * current_price
        
        # Gross PnL
        gross_pnl = mark_value_usd - entry_value_usd
        
        # Subtract estimated fees
        fee_usd = entry_value_usd * self.estimated_fee_pct
        net_pnl = gross_pnl - fee_usd
        
        return net_pnl
    
    def _evaluate_entry(
        self,
        symbol: str,
        rsi_result: Optional[Any], 
        price: float, 
        state: Dict[str, Any]
    ) -> StrategyDecision:
        """Evaluate entry conditions."""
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
        
        # Check consecutive low RSI
        if not self._check_consecutive_low_rsi(symbol, rsi_result, state):
            session = self._get_session_state(state)
            counter_key = f'consecutive_low_rsi_candles_{symbol}'
            count = session.get(counter_key, 0)
            return StrategyDecision(
                action='hold',
                reason=f'rsi_consecutive_{count}/{self.consecutive_ticks}'
            )
        
        # Entry conditions met
        base_size = 1.0 / max(1, self.max_open_positions)
        
        # Apply tier-based sizing
        size_pct = self._apply_tier_sizing(base_size, symbol)
        
        # Store USD profit target
        return StrategyDecision(
            action='enter',
            size_pct=size_pct,
            reason=f'rsi_low_consecutive_{self.consecutive_ticks}',
            profit_target_usd=self.profit_target_usd,
            time_stop_seconds=self.hard_force_sell_seconds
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
        entry_value_usd = position.get('entry_value_usd')
        
        if not entry_time or not entry_price or not entry_value_usd:
            # Missing position data, force exit
            return StrategyDecision(
                action='exit',
                reason='missing_position_data',
                is_forced_exit=True
            )
        
        age_seconds = now_ts - entry_time
        
        # Hard force sell
        if age_seconds >= self.hard_force_sell_seconds:
            return StrategyDecision(
                action='exit',
                reason='hard_force_sell',
                is_forced_exit=True
            )
        
        # Check USD profit target (within window)
        if age_seconds <= self.profit_window_seconds:
            net_pnl = self._calculate_usd_pnl(entry_price, price, entry_value_usd)
            
            if net_pnl >= self.profit_target_usd:
                return StrategyDecision(
                    action='exit',
                    reason=f'usd_target_hit_${net_pnl:.2f}'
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
        Evaluate RSI scalp strategy.
        
        Args:
            symbol: Asset symbol
            rsi_result: RSI result with .rsi attribute
            price: Current price
            state: Bot state
            now_ts: Current timestamp
        
        Returns:
            StrategyDecision
        """
        if now_ts is None:
            now_ts = time.time()
        
        # Check if in position for this symbol
        if self._in_position_for_symbol(symbol, state):
            return self._evaluate_exit(symbol, price, state, now_ts)
        else:
            return self._evaluate_entry(symbol, rsi_result, price, state)
