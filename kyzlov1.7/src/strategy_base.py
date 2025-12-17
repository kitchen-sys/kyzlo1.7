"""
Base strategy interface for all trading strategies.

All strategy implementations must inherit from BaseStrategy and implement
the required methods to ensure consistent interface across strategy types.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Any, Dict


@dataclass
class StrategyDecision:
    """
    Decision output from strategy evaluation.
    
    Attributes:
        action: 'enter', 'exit', or 'hold'
        size_pct: Position size as percentage of capital (for entry)
        reason: Human-readable reason for the decision
        is_forced_exit: True if exit was forced (time stop, etc.)
        tp1_price: Take profit 1 target price
        tp2_price: Take profit 2 target price
        time_stop_seconds: Maximum position hold time
        profit_target_usd: Absolute USD profit target (for RSI scalp)
        profit_window_seconds: Time window for profit target
    """
    action: str  # 'enter' | 'exit' | 'hold'
    reason: Optional[str] = None
    size_pct: Optional[float] = None
    is_forced_exit: bool = False
    tp1_price: Optional[float] = None
    tp2_price: Optional[float] = None
    time_stop_seconds: Optional[int] = None
    profit_target_usd: Optional[float] = None
    profit_window_seconds: Optional[int] = None


class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    
    All strategies must implement:
    - evaluate(): Main decision logic
    - get_warmup_ticks(): Required RSI warmup period
    """
    
    def __init__(self, profile_config: Dict[str, Any]):
        """
        Initialize strategy with profile configuration.
        
        Args:
            profile_config: Complete profile dict from settings
        """
        self.profile_config = profile_config
        self.indicator_config = profile_config.get('indicator', {})
        self.entry_config = profile_config.get('entry', {})
        self.exit_config = profile_config.get('exit', {})
        self.risk_config = profile_config.get('risk', {})
        
        # Common indicator settings
        self.rsi_period = int(self.indicator_config.get('rsi_period', 14))
        self.warmup_ticks = int(self.indicator_config.get('warmup_ticks', self.rsi_period * 3))
        
        # Common entry settings
        self.max_open_positions = int(self.entry_config.get('max_open_positions', 1))
        self.max_positions_per_symbol = int(self.entry_config.get('max_positions_per_symbol', 1))
        self.min_expected_edge_bps = int(self.entry_config.get('min_expected_edge_bps', 8))
        
        # Token tiers (loaded externally)
        self.token_tiers: Dict[str, str] = {}  # symbol -> tier ('A' or 'B')
        self.tier_sizing_multipliers: Dict[str, float] = {'A': 1.0, 'B': 0.5}
    
    @abstractmethod
    def evaluate(
        self, 
        symbol: str, 
        rsi_result: Optional[Any], 
        price: float, 
        state: Dict[str, Any], 
        now_ts: Optional[float] = None
    ) -> StrategyDecision:
        """
        Evaluate market conditions and return trading decision.
        
        Args:
            symbol: Asset symbol
            rsi_result: RSI calculation result with .rsi and .is_ready attributes
            price: Current market price
            state: Bot state dict with position, session, counters, etc.
            now_ts: Current timestamp (optional)
        
        Returns:
            StrategyDecision with action and parameters
        """
        pass
    
    @abstractmethod
    def get_warmup_ticks(self) -> int:
        """
        Get required number of warmup ticks before strategy is ready.
        
        Returns:
            Number of ticks needed to warm up indicators
        """
        pass
    
    def _check_kill_switch(self, state: Dict[str, Any]) -> bool:
        """Check if kill switch is active."""
        kill_switch = state.get('kill_switch', {})
        # Handle both dict format {'active': True} and bool format
        if isinstance(kill_switch, bool):
            return kill_switch
        return bool(kill_switch.get('active', False))
    
    def _check_buys_disabled(self, state: Dict[str, Any]) -> bool:
        """Check if buys are disabled in current session."""
        session = state.get('session', {})
        return bool(session.get('buys_disabled', False))
    
    def _get_position_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract position state from bot state."""
        return state.get('position', {})
    
    def _get_session_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract session state from bot state."""
        return state.get('session', {})
    
    def _in_position(self, state: Dict[str, Any]) -> bool:
        """Check if currently in a position."""
        position = self._get_position_state(state)
        return bool(position.get('in_position', False))
    
    def _get_positions_by_symbol(self, state: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """Get all positions grouped by symbol."""
        return state.get('positions', {})
    
    def _in_position_for_symbol(self, symbol: str, state: Dict[str, Any]) -> bool:
        """Check if currently in position for specific symbol."""
        positions = self._get_positions_by_symbol(state)
        return symbol in positions and positions[symbol].get('in_position', False)
    
    def _get_position_for_symbol(self, symbol: str, state: Dict[str, Any]) -> Dict[str, Any]:
        """Get position state for specific symbol."""
        positions = self._get_positions_by_symbol(state)
        return positions.get(symbol, {})
    
    def _count_open_positions(self, state: Dict[str, Any]) -> int:
        """Count total open positions across all symbols."""
        positions = self._get_positions_by_symbol(state)
        return sum(1 for pos in positions.values() if pos.get('in_position', False))
    
    def _apply_tier_sizing(self, base_size_pct: float, symbol: str) -> float:
        """Apply tier-based sizing multiplier."""
        tier = self.token_tiers.get(symbol, 'B')  # Default to B (safer)
        multiplier = self.tier_sizing_multipliers.get(tier, 0.5)
        return base_size_pct * multiplier
    
    def set_token_tiers(self, tiers: Dict[str, str], sizing_multipliers: Dict[str, float]) -> None:
        """Set token tier configuration."""
        self.token_tiers = tiers
        self.tier_sizing_multipliers = sizing_multipliers
