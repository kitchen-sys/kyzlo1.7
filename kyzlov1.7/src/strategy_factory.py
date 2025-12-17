"""
Strategy factory for creating strategy instances based on profile configuration.

Supports:
- mean_reversion: Conservative overnight mean reversion (ASIA_MR)
- rsi_scalp: Aggressive RSI scalping with USD targets (USA_RSI)
"""
from typing import Dict, Any
from strategy_base import BaseStrategy


class StrategyFactoryError(Exception):
    """Raised when strategy factory encounters an error."""
    pass


class StrategyFactory:
    """
    Factory for creating trading strategy instances.
    
    Determines strategy type from profile configuration and instantiates
    the appropriate strategy class.
    """
    
    @staticmethod
    def create_strategy(profile_config: Dict[str, Any]) -> BaseStrategy:
        """
        Create a strategy instance based on profile configuration.
        
        Args:
            profile_config: Complete profile dict with strategy.type field
        
        Returns:
            Instantiated strategy object inheriting from BaseStrategy
            
        Raises:
            StrategyFactoryError: If strategy type is unknown or configuration invalid
        """
        if not isinstance(profile_config, dict):
            raise StrategyFactoryError("profile_config must be a dict")
        
        strategy_config = profile_config.get('strategy')
        if not strategy_config:
            raise StrategyFactoryError("profile_config must contain 'strategy' section")
        
        strategy_type = strategy_config.get('type')
        if not strategy_type:
            raise StrategyFactoryError("strategy.type is required")
        
        # Import strategy classes here to avoid circular imports
        if strategy_type == 'mean_reversion':
            from strategy_mean_reversion import MeanReversionStrategy
            return MeanReversionStrategy(profile_config)
        
        elif strategy_type == 'rsi_scalp':
            from strategy_rsi_scalp import RSIScalpStrategy
            return RSIScalpStrategy(profile_config)
        
        else:
            raise StrategyFactoryError(
                f"Unknown strategy type: '{strategy_type}'. "
                f"Supported types: 'mean_reversion', 'rsi_scalp'"
            )
    
    @staticmethod
    def get_supported_strategies() -> list:
        """Get list of supported strategy types."""
        return ['mean_reversion', 'rsi_scalp']
