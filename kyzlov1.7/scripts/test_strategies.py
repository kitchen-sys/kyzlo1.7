"""
Tests for Phase 4-6: Strategy Factory and Implementations

Tests:
- Factory creates correct strategy types
- MeanReversionStrategy entry/exit logic
- RSIScalpStrategy entry/exit logic  
- USD profit calculations
- Session limits (plays, buys disabled)
- Forced exits
"""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from strategy_factory import StrategyFactory
from strategy_mean_reversion import MeanReversionStrategy
from strategy_rsi_scalp import RSIScalpStrategy
import time


def test_factory_creates_mean_reversion():
    """Test factory creates MeanReversionStrategy."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {
                'lookback_ticks': 36,
                'min_deviation_bps': 45,
                'confirm_reversion_ticks': 2
            },
            'position_size': {'size_multiplier': 0.6},
            'max_plays_per_session': 3,
            'max_open_positions': 1,
            'warmup_ticks': 40
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'tp1_window_seconds': 2400,
            'time_stop_seconds': 4800
        }
    }
    
    strategy = StrategyFactory.create_strategy(profile_config)
    assert isinstance(strategy, MeanReversionStrategy), "Factory should create MeanReversionStrategy"
    assert strategy.lookback_ticks == 36
    assert strategy.min_deviation_bps == 45
    print("✓ Factory creates MeanReversionStrategy")


def test_factory_creates_rsi_scalp():
    """Test factory creates RSIScalpStrategy."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {
                'entry_rsi_low': 25,
                'consecutive_ticks': 2
            },
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.35,
            'profit_window_seconds': 600,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = StrategyFactory.create_strategy(profile_config)
    assert isinstance(strategy, RSIScalpStrategy), "Factory should create RSIScalpStrategy"
    assert strategy.entry_rsi_low == 25
    assert strategy.profit_target_usd == 0.35
    print("✓ Factory creates RSIScalpStrategy")


def test_mean_reversion_entry_insufficient_history():
    """Test MR strategy requires sufficient price history."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {
                'lookback_ticks': 36,
                'min_deviation_bps': 45,
                'confirm_reversion_ticks': 2
            },
            'position_size': {'size_multiplier': 0.6},
            'max_plays_per_session': 3,
            'max_open_positions': 1,
            'warmup_ticks': 40
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'tp1_window_seconds': 2400,
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    state = {'session': {}, 'position': {}, 'kill_switch': False}
    
    # Not enough history
    decision = strategy.evaluate('SOL', None, 100.0, state)
    assert decision.action == 'hold'
    assert 'insufficient_price_history' in decision.reason
    print("✓ MR strategy requires sufficient history")


def test_mean_reversion_entry_deviation():
    """Test MR strategy detects price deviation."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {
                'lookback_ticks': 10,
                'min_deviation_bps': 100,  # 1%
                'confirm_reversion_ticks': 2
            },
            'position_size': {'size_multiplier': 0.6},
            'max_plays_per_session': 3,
            'max_open_positions': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'tp1_window_seconds': 2400,
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    state = {'session': {}, 'position': {}, 'kill_switch': False}
    
    # Build price history around 100
    for i in range(10):
        strategy.evaluate('SOL', None, 100.0, state)
    
    # Add deviation below mean (98.0 is 2% below = 200 bps)
    strategy.evaluate('SOL', None, 98.0, state)
    
    # Add reversion ticks (moving back up)
    strategy.evaluate('SOL', None, 98.2, state)
    decision = strategy.evaluate('SOL', None, 98.4, state)
    
    # Should enter (deviation > 100 bps, price reverting)
    assert decision.action == 'enter'
    assert decision.size_pct > 0
    assert decision.tp1_price is not None
    print("✓ MR strategy detects deviation and reversion")


def test_mean_reversion_max_plays():
    """Test MR strategy respects max plays per session."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {
                'lookback_ticks': 10,
                'min_deviation_bps': 50,
                'confirm_reversion_ticks': 2
            },
            'position_size': {'size_multiplier': 0.6},
            'max_plays_per_session': 2,  # Max 2 plays
            'max_open_positions': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'tp1_window_seconds': 2400,
            'time_stop_seconds': 4800
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    state = {
        'session': {'plays_taken': 2},  # Already taken 2 plays
        'position': {}, 
        'kill_switch': False
    }
    
    # Build price history
    for i in range(10):
        strategy.evaluate('SOL', None, 100.0, state)
    
    decision = strategy.evaluate('SOL', None, 95.0, state)
    assert decision.action == 'hold'
    assert 'max_plays_reached' in decision.reason
    print("✓ MR strategy respects max plays limit")


def test_mean_reversion_time_stop():
    """Test MR strategy forces exit at time stop."""
    profile_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {'lookback_ticks': 10},
            'max_open_positions': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'tp1_window_seconds': 2400,
            'time_stop_seconds': 100  # 100 second time stop
        }
    }
    
    strategy = MeanReversionStrategy(profile_config)
    now = time.time()
    state = {
        'session': {},
        'position': {
            'entry_time': now - 150,  # 150 seconds ago (past time stop)
            'entry_price': 100.0,
            'in_position': True
        },
        'kill_switch': False
    }
    
    decision = strategy.evaluate('SOL', None, 100.5, state, now_ts=now)
    assert decision.action == 'exit'
    assert decision.is_forced_exit is True
    assert 'time_stop' in decision.reason
    print("✓ MR strategy forces exit at time stop")


def test_rsi_scalp_consecutive_check():
    """Test RSI scalp requires consecutive low RSI."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {
                'entry_rsi_low': 25,
                'consecutive_ticks': 2
            },
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.35,
            'profit_window_seconds': 600,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    state = {'session': {}, 'position': {}, 'kill_switch': False}
    
    # First low RSI tick
    rsi_result = {'rsi': 20}
    decision = strategy.evaluate('SOL', rsi_result, 100.0, state)
    assert decision.action == 'hold'
    assert 'rsi_consecutive_1/2' in decision.reason
    
    # Second consecutive low RSI tick
    decision = strategy.evaluate('SOL', rsi_result, 100.0, state)
    assert decision.action == 'enter'
    assert 'rsi_low_consecutive_2' in decision.reason
    print("✓ RSI scalp requires consecutive low RSI")


def test_rsi_scalp_usd_pnl():
    """Test RSI scalp USD PnL calculation."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.50,
            'profit_window_seconds': 600,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    
    # Test calculation
    entry_price = 100.0
    current_price = 101.0  # 1% gain
    entry_value_usd = 100.0  # $100 position
    
    net_pnl = strategy._calculate_usd_pnl(entry_price, current_price, entry_value_usd)
    
    # Gross PnL = $1 (1% of $100)
    # Fees = $0.60 (0.6% of $100)
    # Net PnL = $0.40
    expected = 1.0 - 0.6
    assert abs(net_pnl - expected) < 0.01
    print("✓ RSI scalp calculates USD PnL correctly")


def test_rsi_scalp_usd_target():
    """Test RSI scalp exits at USD target."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.50,
            'profit_window_seconds': 600,
            'hard_force_sell_seconds': 1080
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    now = time.time()
    state = {
        'session': {},
        'position': {
            'entry_time': now - 100,  # 100 seconds ago (within window)
            'entry_price': 100.0,
            'entry_value_usd': 100.0,
            'in_position': True
        },
        'kill_switch': False
    }
    
    # Price up 2% = $2 gross - $0.60 fees = $1.40 net (above $0.50 target)
    decision = strategy.evaluate('SOL', None, 102.0, state, now_ts=now)
    assert decision.action == 'exit'
    assert 'usd_target_hit' in decision.reason
    print("✓ RSI scalp exits at USD target")


def test_rsi_scalp_hard_force():
    """Test RSI scalp hard force sell."""
    profile_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.50,
            'profit_window_seconds': 600,
            'hard_force_sell_seconds': 100  # 100 second hard force
        }
    }
    
    strategy = RSIScalpStrategy(profile_config)
    now = time.time()
    state = {
        'session': {},
        'position': {
            'entry_time': now - 150,  # 150 seconds ago (past hard force)
            'entry_price': 100.0,
            'entry_value_usd': 100.0,
            'in_position': True
        },
        'kill_switch': False
    }
    
    decision = strategy.evaluate('SOL', None, 99.0, state, now_ts=now)
    assert decision.action == 'exit'
    assert decision.is_forced_exit is True
    assert 'hard_force_sell' in decision.reason
    print("✓ RSI scalp hard force sell works")


def test_buys_disabled():
    """Test strategies respect buys_disabled flag."""
    mr_config = {
        'strategy': {'type': 'mean_reversion'},
        'entry': {
            'mr': {'lookback_ticks': 10, 'min_deviation_bps': 50, 'confirm_reversion_ticks': 2},
            'position_size': {'size_multiplier': 0.6},
            'max_plays_per_session': 3,
            'max_open_positions': 1,
            'warmup_ticks': 15
        },
        'exit': {
            'profit_targets_pct': [0.0015, 0.0022],
            'time_stop_seconds': 4800
        }
    }
    
    rsi_config = {
        'strategy': {'type': 'rsi_scalp'},
        'entry': {
            'rsi': {'entry_rsi_low': 25, 'consecutive_ticks': 2},
            'max_open_positions': 1,
            'warmup_ticks': 20
        },
        'exit': {
            'profit_target_usd': 0.35,
            'hard_force_sell_seconds': 1080
        }
    }
    
    mr_strategy = MeanReversionStrategy(mr_config)
    rsi_strategy = RSIScalpStrategy(rsi_config)
    
    state = {
        'session': {'buys_disabled': True},
        'position': {},
        'kill_switch': False
    }
    
    # Test MR
    mr_decision = mr_strategy.evaluate('SOL', None, 95.0, state)
    assert mr_decision.action == 'hold'
    assert 'buys_disabled' in mr_decision.reason
    
    # Test RSI
    rsi_result = {'rsi': 20}
    rsi_decision = rsi_strategy.evaluate('SOL', rsi_result, 100.0, state)
    assert rsi_decision.action == 'hold'
    assert 'buys_disabled' in rsi_decision.reason
    
    print("✓ Both strategies respect buys_disabled flag")


if __name__ == '__main__':
    print("\n=== Phase 4-6 Strategy Tests ===\n")
    
    try:
        test_factory_creates_mean_reversion()
        test_factory_creates_rsi_scalp()
        test_mean_reversion_entry_insufficient_history()
        test_mean_reversion_entry_deviation()
        test_mean_reversion_max_plays()
        test_mean_reversion_time_stop()
        test_rsi_scalp_consecutive_check()
        test_rsi_scalp_usd_pnl()
        test_rsi_scalp_usd_target()
        test_rsi_scalp_hard_force()
        test_buys_disabled()
        
        print("\n✅ All Phase 4-6 tests passed!\n")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
