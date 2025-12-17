"""
Tests for multi-coin trading support.

Tests:
- Token tier loading
- Per-symbol position tracking
- Tier-based sizing
- Multi-symbol RSI tracking
- Max positions enforcement
"""
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from token_tiers import load_token_tiers, get_enabled_symbols, configure_strategy_tiers
from strategy_mean_reversion import MeanReversionStrategy
from strategy_rsi_scalp import RSIScalpStrategy


def test_load_token_tiers():
    """Test loading token tiers from tokens.json."""
    tiers = load_token_tiers('config/tokens.json')
    
    assert 'SOL' in tiers, "SOL should be in tiers"
    assert tiers['SOL'] == 'A', "SOL should be tier A"
    assert 'JUP' in tiers and tiers['JUP'] == 'A'
    assert 'BONK' in tiers and tiers['BONK'] == 'B'
    assert 'WIF' in tiers and tiers['WIF'] == 'B'
    
    print("✓ Token tiers loaded correctly")


def test_get_enabled_symbols():
    """Test getting enabled symbols from settings."""
    with open('config/settings.json', 'r') as f:
        settings = json.load(f)
    
    with open('config/tokens.json', 'r') as f:
        tokens_cfg = json.load(f)
    
    enabled = get_enabled_symbols(settings, tokens_cfg)
    
    assert 'SOL' in enabled, "SOL should be enabled"
    assert 'JUP' in enabled, "JUP should be enabled"
    assert 'USDC' not in enabled, "USDC (stable) should not be in enabled symbols"
    
    print("✓ Enabled symbols extracted correctly")


def test_tier_based_sizing():
    """Test tier-based sizing multipliers."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {'lookback_ticks': 10},
            'position_size': {'size_multiplier': 0.6},
            'max_open_positions': 2,
            'max_positions_per_symbol': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    
    # Set tiers manually
    strategy.set_token_tiers(
        {'SOL': 'A', 'BONK': 'B'},
        {'A': 1.0, 'B': 0.5}
    )
    
    # Test Tier A sizing (SOL)
    base_size = 0.3  # 30% base
    sol_size = strategy._apply_tier_sizing(base_size, 'SOL')
    assert sol_size == 0.3, f"Tier A (SOL) should be 1.0x: {sol_size}"
    
    # Test Tier B sizing (BONK)
    bonk_size = strategy._apply_tier_sizing(base_size, 'BONK')
    assert bonk_size == 0.15, f"Tier B (BONK) should be 0.5x: {bonk_size}"
    
    print("✓ Tier-based sizing works correctly")


def test_multi_symbol_positions():
    """Test tracking positions for multiple symbols."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {'lookback_ticks': 10, 'min_deviation_bps': 50, 'confirm_reversion_ticks': 2},
            'position_size': {'size_multiplier': 0.6},
            'max_open_positions': 2,
            'max_positions_per_symbol': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    
    # State with positions for SOL and JUP
    state = {
        'session': {},
        'positions': {
            'SOL': {'in_position': True, 'entry_price': 100.0, 'entry_time': 1000},
            'JUP': {'in_position': True, 'entry_price': 1.5, 'entry_time': 1100}
        },
        'kill_switch': False
    }
    
    # Check position counts
    assert strategy._in_position_for_symbol('SOL', state) is True
    assert strategy._in_position_for_symbol('JUP', state) is True
    assert strategy._in_position_for_symbol('BONK', state) is False
    
    total_positions = strategy._count_open_positions(state)
    assert total_positions == 2, f"Should have 2 open positions, got {total_positions}"
    
    # Try to enter BONK - should be rejected (max 2 positions)
    for i in range(10):
        strategy.evaluate('BONK', None, 1.0, state)
    
    decision = strategy.evaluate('BONK', None, 0.90, state)
    assert decision.action == 'hold'
    assert 'max_positions' in decision.reason
    
    print("✓ Multi-symbol position tracking works")


def test_per_symbol_rsi_tracking():
    """Test RSI consecutive tracking per symbol."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 2,
            'max_positions_per_symbol': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.35,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    state = {'session': {}, 'positions': {}, 'kill_switch': False}
    
    # SOL: First low RSI
    rsi_low = {'rsi': 20}
    decision_sol1 = strategy.evaluate('SOL', rsi_low, 100.0, state)
    assert decision_sol1.action == 'hold'
    assert 'rsi_consecutive_1' in decision_sol1.reason
    
    # JUP: First low RSI (separate counter)
    decision_jup1 = strategy.evaluate('JUP', rsi_low, 1.5, state)
    assert decision_jup1.action == 'hold'
    assert 'rsi_consecutive_1' in decision_jup1.reason
    
    # SOL: Second consecutive low RSI -> should enter
    decision_sol2 = strategy.evaluate('SOL', rsi_low, 100.0, state)
    assert decision_sol2.action == 'enter'
    
    # JUP: Second consecutive low RSI -> should enter
    decision_jup2 = strategy.evaluate('JUP', rsi_low, 1.5, state)
    assert decision_jup2.action == 'enter'
    
    print("✓ Per-symbol RSI tracking works")


def test_max_positions_enforcement():
    """Test max_open_positions limit across symbols."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {'lookback_ticks': 10, 'min_deviation_bps': 50, 'confirm_reversion_ticks': 2},
            'position_size': {'size_multiplier': 0.6},
            'max_open_positions': 2,  # Max 2 total positions
            'max_positions_per_symbol': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    
    # Already have 2 positions
    state = {
        'session': {},
        'positions': {
            'SOL': {'in_position': True, 'entry_price': 100.0, 'entry_time': 1000},
            'JUP': {'in_position': True, 'entry_price': 1.5, 'entry_time': 1100}
        },
        'kill_switch': False
    }
    
    # Build price history for BONK
    for i in range(10):
        strategy.evaluate('BONK', None, 1.0, state)
    
    # Try to enter BONK with deviation
    strategy.evaluate('BONK', None, 0.95, state)  # Deviation
    strategy.evaluate('BONK', None, 0.96, state)  # Reversion
    decision = strategy.evaluate('BONK', None, 0.97, state)
    
    # Should be rejected due to max_open_positions=2
    assert decision.action == 'hold'
    assert 'max_positions_2/2' in decision.reason
    
    print("✓ Max positions limit enforced across symbols")


def test_already_in_position_per_symbol():
    """Test that can't enter same symbol twice."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 3,
            'max_positions_per_symbol': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.35,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    
    # Build up consecutive RSI for SOL first (not in position yet)
    state = {
        'session': {},
        'positions': {},
        'kill_switch': False
    }
    
    rsi_low = {'rsi': 20}
    
    # First tick
    strategy.evaluate('SOL', rsi_low, 100.0, state)
    
    # Second tick - should enter
    decision_enter = strategy.evaluate('SOL', rsi_low, 100.0, state)
    assert decision_enter.action == 'enter'
    
    # Now simulate being in position
    state['positions'] = {
        'SOL': {
            'in_position': True,
            'entry_price': 100.0,
            'entry_time': 1000,
            'entry_value_usd': 100.0
        }
    }
    
    # Try to evaluate again - should go to exit logic, not entry
    # (Even though RSI is still low, we're in position so we evaluate exit)
    decision = strategy.evaluate('SOL', rsi_low, 100.0, state, now_ts=1500)
    
    # Should be evaluating exit, not trying to enter again
    assert decision.action in ['hold', 'exit'], f"Should not try to enter when already in position, got {decision.action}"
    
    print("✓ Prevents duplicate position in same symbol")


if __name__ == '__main__':
    print("\n=== Multi-Coin Trading Tests ===\n")
    
    try:
        test_load_token_tiers()
        test_get_enabled_symbols()
        test_tier_based_sizing()
        test_multi_symbol_positions()
        test_per_symbol_rsi_tracking()
        test_max_positions_enforcement()
        test_already_in_position_per_symbol()
        
        print("\n✅ All multi-coin tests passed!\n")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
