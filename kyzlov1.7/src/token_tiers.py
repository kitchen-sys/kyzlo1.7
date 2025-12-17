"""
Token tier management and strategy configuration.

Loads token tiers from tokens.json and configures strategies
with tier-based sizing multipliers.
"""
import json
import os
from typing import Dict, List, Optional
from strategy_base import BaseStrategy


def load_token_tiers(tokens_path: str = 'config/tokens.json') -> Dict[str, str]:
    """
    Load token tier mappings from tokens.json.
    
    Args:
        tokens_path: Path to tokens.json file
    
    Returns:
        Dict mapping symbol -> tier ('A' or 'B')
    """
    if not os.path.exists(tokens_path):
        return {}
    
    with open(tokens_path, 'r') as f:
        tokens_cfg = json.load(f)
    
    tiers = tokens_cfg.get('tiers', {})
    
    # Invert tier structure: {'A': ['SOL', 'JUP']} -> {'SOL': 'A', 'JUP': 'A'}
    token_tiers = {}
    for tier, symbols in tiers.items():
        for symbol in symbols:
            token_tiers[symbol] = tier
    
    return token_tiers


def get_enabled_symbols(settings: Dict, tokens_cfg: Dict) -> List[str]:
    """
    Get list of enabled trading symbols.
    
    Args:
        settings: Settings dict from settings.json
        tokens_cfg: Tokens config from tokens.json
    
    Returns:
        List of enabled symbol strings
    """
    trading_cfg = settings.get('trading', {})
    enabled = trading_cfg.get('enabled_symbols', [])
    
    # Validate symbols exist in tokens.json
    all_tokens = tokens_cfg.get('tokens', [])
    stables = tokens_cfg.get('stables', [])
    
    valid_symbols = []
    for symbol in enabled:
        if symbol in all_tokens and symbol not in stables:
            valid_symbols.append(symbol)
    
    return valid_symbols


def configure_strategy_tiers(
    strategy: BaseStrategy,
    settings: Dict,
    tokens_path: str = 'config/tokens.json'
) -> None:
    """
    Configure strategy with token tier information.
    
    Args:
        strategy: Strategy instance to configure
        settings: Settings dict from settings.json
        tokens_path: Path to tokens.json
    """
    # Load token tiers
    token_tiers = load_token_tiers(tokens_path)
    
    # Get sizing multipliers from settings
    trading_cfg = settings.get('trading', {})
    use_tiers = trading_cfg.get('use_token_tiers', True)
    
    if use_tiers:
        tier_multipliers = trading_cfg.get('tier_sizing_multipliers', {'A': 1.0, 'B': 0.5})
    else:
        # No tier-based sizing, all tokens treated equally
        tier_multipliers = {'A': 1.0, 'B': 1.0}
    
    # Configure strategy
    strategy.set_token_tiers(token_tiers, tier_multipliers)


def get_tier_for_symbol(symbol: str, tokens_path: str = 'config/tokens.json') -> str:
    """
    Get tier for a specific symbol.
    
    Args:
        symbol: Token symbol
        tokens_path: Path to tokens.json
    
    Returns:
        Tier string ('A' or 'B'), defaults to 'B'
    """
    tiers = load_token_tiers(tokens_path)
    return tiers.get(symbol, 'B')
