#!/usr/bin/env python3
"""
Unit tests for Phases 1-3: Configuration, Scheduler, and Session State

Run: python scripts/test_foundation.py
"""
import sys
import json
from pathlib import Path
from datetime import datetime, time
from zoneinfo import ZoneInfo

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from config_loader import (
    validate_time_format, parse_time_string, validate_timezone,
    validate_schedule, validate_profile, validate_settings,
    ConfigValidationError
)
from scheduler import Scheduler, SchedulerError
from state import SessionState, BotState, StateManager


def test_time_format_validation():
    """Test time format validation."""
    print("\n=== Testing Time Format Validation ===")
    
    # Valid formats
    assert validate_time_format("00:00"), "Failed: 00:00"
    assert validate_time_format("12:30"), "Failed: 12:30"
    assert validate_time_format("23:59"), "Failed: 23:59"
    assert validate_time_format("07:00"), "Failed: 07:00"
    assert validate_time_format("22:00"), "Failed: 22:00"
    
    # Invalid formats
    assert not validate_time_format("24:00"), "Should fail: 24:00"
    assert not validate_time_format("12:60"), "Should fail: 12:60"
    assert not validate_time_format("7:00"), "Should fail: 7:00 (missing leading zero)"
    assert not validate_time_format("12:5"), "Should fail: 12:5"
    assert not validate_time_format("abc"), "Should fail: abc"
    
    print("✓ Time format validation passed")


def test_time_parsing():
    """Test time string parsing."""
    print("\n=== Testing Time Parsing ===")
    
    t1 = parse_time_string("07:00")
    assert t1.hour == 7 and t1.minute == 0, "Failed to parse 07:00"
    
    t2 = parse_time_string("22:00")
    assert t2.hour == 22 and t2.minute == 0, "Failed to parse 22:00"
    
    t3 = parse_time_string("12:30")
    assert t3.hour == 12 and t3.minute == 30, "Failed to parse 12:30"
    
    try:
        parse_time_string("25:00")
        assert False, "Should have raised error for 25:00"
    except ConfigValidationError:
        pass
    
    print("✓ Time parsing passed")


def test_timezone_validation():
    """Test timezone validation."""
    print("\n=== Testing Timezone Validation ===")
    
    assert validate_timezone("America/New_York"), "Failed: America/New_York"
    assert validate_timezone("UTC"), "Failed: UTC"
    assert validate_timezone("Europe/London"), "Failed: Europe/London"
    
    assert not validate_timezone("Invalid/Timezone"), "Should fail: Invalid/Timezone"
    assert not validate_timezone(""), "Should fail: empty string"
    
    print("✓ Timezone validation passed")


def test_schedule_validation():
    """Test schedule configuration validation."""
    print("\n=== Testing Schedule Validation ===")
    
    # Valid schedule
    valid_schedule = {
        "timezone": "America/New_York",
        "switches": [
            {"from": "22:00", "to": "07:00", "profile": "ASIA_MR"},
            {"from": "07:00", "to": "22:00", "profile": "USA_RSI"}
        ]
    }
    
    try:
        validate_schedule(valid_schedule)
        print("✓ Valid schedule accepted")
    except ConfigValidationError as e:
        assert False, f"Valid schedule rejected: {e}"
    
    # Missing timezone
    invalid_schedule = {
        "switches": [{"from": "07:00", "to": "22:00", "profile": "USA_RSI"}]
    }
    
    try:
        validate_schedule(invalid_schedule)
        assert False, "Should have rejected schedule without timezone"
    except ConfigValidationError:
        print("✓ Missing timezone rejected")
    
    # Invalid time format
    invalid_time = {
        "timezone": "America/New_York",
        "switches": [{"from": "7:00", "to": "22:00", "profile": "USA_RSI"}]
    }
    
    try:
        validate_schedule(invalid_time)
        assert False, "Should have rejected invalid time format"
    except ConfigValidationError:
        print("✓ Invalid time format rejected")


def test_profile_validation():
    """Test profile configuration validation."""
    print("\n=== Testing Profile Validation ===")
    
    # Valid mean reversion profile
    valid_mr_profile = {
        "strategy": {"type": "mean_reversion"},
        "indicator": {"rsi_period": 14, "warmup_ticks": 70},
        "entry": {
            "max_open_positions": 1,
            "min_expected_edge_bps": 10,
            "max_plays_per_session": 3,
            "mr": {
                "lookback_ticks": 36,
                "min_deviation_bps": 45,
                "confirm_reversion_ticks": 2
            }
        },
        "exit": {
            "profit_targets_pct": [0.0015, 0.0022],
            "time_stop_seconds": 4800
        },
        "risk": {
            "max_consecutive_losses": 2,
            "max_consecutive_failures": 3,
            "daily_max_drawdown_pct": 5.0,
            "pause_seconds_on_trip": 3600,
            "max_trade_count_per_day": 12
        }
    }
    
    try:
        validate_profile("ASIA_MR", valid_mr_profile)
        print("✓ Valid mean reversion profile accepted")
    except ConfigValidationError as e:
        assert False, f"Valid MR profile rejected: {e}"
    
    # Valid RSI scalp profile
    valid_rsi_profile = {
        "strategy": {"type": "rsi_scalp"},
        "indicator": {"rsi_period": 14, "warmup_ticks": 42},
        "entry": {
            "entry_rsi": 25,
            "max_open_positions": 1,
            "min_expected_edge_bps": 8,
            "rsi_confirm": {"mode": "two_consecutive", "consecutive_ticks": 2}
        },
        "exit": {
            "profit_target_usd": 0.35,
            "profit_window_seconds": 600,
            "hard_force_sell_seconds": 1080
        },
        "risk": {
            "max_consecutive_losses": 3,
            "max_consecutive_failures": 3,
            "daily_max_drawdown_pct": 5.0,
            "pause_seconds_on_trip": 3600,
            "max_trade_count_per_day": 50
        }
    }
    
    try:
        validate_profile("USA_RSI", valid_rsi_profile)
        print("✓ Valid RSI scalp profile accepted")
    except ConfigValidationError as e:
        assert False, f"Valid RSI profile rejected: {e}"
    
    # Missing required section
    invalid_profile = {
        "strategy": {"type": "mean_reversion"},
        "indicator": {"rsi_period": 14, "warmup_ticks": 70}
        # Missing entry, exit, risk
    }
    
    try:
        validate_profile("INCOMPLETE", invalid_profile)
        assert False, "Should have rejected incomplete profile"
    except ConfigValidationError:
        print("✓ Incomplete profile rejected")


def test_scheduler_basic():
    """Test basic scheduler functionality."""
    print("\n=== Testing Scheduler Basic Functionality ===")
    
    schedule_config = {
        "timezone": "America/New_York",
        "switches": [
            {"from": "22:00", "to": "07:00", "profile": "ASIA_MR"},
            {"from": "07:00", "to": "22:00", "profile": "USA_RSI"}
        ]
    }
    
    scheduler = Scheduler(schedule_config)
    print("✓ Scheduler initialized")
    
    # Test during USA hours (12:00 NY time)
    ny_tz = ZoneInfo("America/New_York")
    usa_time = datetime(2025, 12, 17, 12, 0, 0, tzinfo=ny_tz)
    
    active = scheduler.get_active_profile(usa_time)
    assert active == "USA_RSI", f"Expected USA_RSI at 12:00, got {active}"
    print("✓ Correctly identified USA_RSI at 12:00")
    
    # Test during ASIA hours (02:00 NY time - overnight)
    asia_time = datetime(2025, 12, 17, 2, 0, 0, tzinfo=ny_tz)
    
    active = scheduler.get_active_profile(asia_time)
    assert active == "ASIA_MR", f"Expected ASIA_MR at 02:00, got {active}"
    print("✓ Correctly identified ASIA_MR at 02:00")


def test_scheduler_midnight_crossing():
    """Test scheduler handles midnight-crossing windows."""
    print("\n=== Testing Midnight-Crossing Windows ===")
    
    schedule_config = {
        "timezone": "America/New_York",
        "switches": [
            {"from": "22:00", "to": "07:00", "profile": "ASIA_MR"},
            {"from": "07:00", "to": "22:00", "profile": "USA_RSI"}
        ]
    }
    
    scheduler = Scheduler(schedule_config)
    ny_tz = ZoneInfo("America/New_York")
    
    # Test at 23:00 (should be ASIA)
    time_23 = datetime(2025, 12, 17, 23, 0, 0, tzinfo=ny_tz)
    assert scheduler.get_active_profile(time_23) == "ASIA_MR", "Failed at 23:00"
    print("✓ ASIA_MR active at 23:00")
    
    # Test at 00:00 (should be ASIA)
    time_00 = datetime(2025, 12, 17, 0, 0, 0, tzinfo=ny_tz)
    assert scheduler.get_active_profile(time_00) == "ASIA_MR", "Failed at 00:00"
    print("✓ ASIA_MR active at 00:00")
    
    # Test at 06:00 (should be ASIA)
    time_06 = datetime(2025, 12, 17, 6, 0, 0, tzinfo=ny_tz)
    assert scheduler.get_active_profile(time_06) == "ASIA_MR", "Failed at 06:00"
    print("✓ ASIA_MR active at 06:00")
    
    # Test at 07:00 (should switch to USA)
    time_07 = datetime(2025, 12, 17, 7, 0, 0, tzinfo=ny_tz)
    assert scheduler.get_active_profile(time_07) == "USA_RSI", "Failed at 07:00"
    print("✓ USA_RSI active at 07:00")
    
    # Test at 21:59 (should be USA)
    time_2159 = datetime(2025, 12, 17, 21, 59, 0, tzinfo=ny_tz)
    assert scheduler.get_active_profile(time_2159) == "USA_RSI", "Failed at 21:59"
    print("✓ USA_RSI active at 21:59")


def test_scheduler_next_switch():
    """Test next switch time calculation."""
    print("\n=== Testing Next Switch Time ===")
    
    schedule_config = {
        "timezone": "America/New_York",
        "switches": [
            {"from": "22:00", "to": "07:00", "profile": "ASIA_MR"},
            {"from": "07:00", "to": "22:00", "profile": "USA_RSI"}
        ]
    }
    
    scheduler = Scheduler(schedule_config)
    ny_tz = ZoneInfo("America/New_York")
    
    # From USA hours, next should be ASIA at 22:00
    usa_time = datetime(2025, 12, 17, 12, 0, 0, tzinfo=ny_tz)
    next_switch, next_profile = scheduler.get_next_switch_time(usa_time)
    
    assert next_profile == "ASIA_MR", f"Expected ASIA_MR next, got {next_profile}"
    assert next_switch.hour == 22, f"Expected switch at 22:00, got {next_switch.hour}:00"
    print(f"✓ From 12:00, next switch to ASIA_MR at {next_switch.strftime('%H:%M')}")
    
    # From ASIA hours, next should be USA at 07:00
    asia_time = datetime(2025, 12, 17, 2, 0, 0, tzinfo=ny_tz)
    next_switch, next_profile = scheduler.get_next_switch_time(asia_time)
    
    assert next_profile == "USA_RSI", f"Expected USA_RSI next, got {next_profile}"
    assert next_switch.hour == 7, f"Expected switch at 07:00, got {next_switch.hour}:00"
    print(f"✓ From 02:00, next switch to USA_RSI at {next_switch.strftime('%H:%M')}")


def test_session_state_reset():
    """Test session state reset functionality."""
    print("\n=== Testing Session State Reset ===")
    
    session = SessionState()
    
    # Set some values
    session.current_profile = "USA_RSI"
    session.forced_loss_count = 2
    session.buys_disabled = True
    session.plays_taken = 3
    session.consecutive_low_rsi_candles = 2
    
    print(f"Before reset: profile={session.current_profile}, forced_loss={session.forced_loss_count}, plays={session.plays_taken}")
    
    # Reset to new profile
    session.reset("ASIA_MR", 1234567890.0)
    
    assert session.current_profile == "ASIA_MR", "Profile not updated"
    assert session.session_start_ts == 1234567890.0, "Start time not set"
    assert session.forced_loss_count == 0, "Forced loss count not reset"
    assert session.buys_disabled == False, "Buys disabled not reset"
    assert session.plays_taken == 0, "Plays taken not reset"
    assert session.consecutive_low_rsi_candles == 0, "RSI candles not reset"
    
    print(f"After reset: profile={session.current_profile}, forced_loss={session.forced_loss_count}, plays={session.plays_taken}")
    print("✓ Session state reset correctly")


def test_bot_state_persistence():
    """Test bot state saving and loading with session state."""
    print("\n=== Testing Bot State Persistence ===")
    
    import tempfile
    import os
    
    # Create temporary state file
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
        temp_path = Path(f.name)
    
    try:
        state_mgr = StateManager(temp_path)
        
        # Create and modify state
        state = state_mgr.load()
        state.session.current_profile = "ASIA_MR"
        state.session.plays_taken = 2
        state.session.buys_disabled = True
        state.global_tick_count = 100
        
        # Save
        state_mgr.save(state)
        print(f"✓ State saved to {temp_path}")
        
        # Load in new manager
        state_mgr2 = StateManager(temp_path)
        loaded_state = state_mgr2.load()
        
        assert loaded_state.session.current_profile == "ASIA_MR", "Profile not persisted"
        assert loaded_state.session.plays_taken == 2, "Plays taken not persisted"
        assert loaded_state.session.buys_disabled == True, "Buys disabled not persisted"
        assert loaded_state.global_tick_count == 100, "Tick count not persisted"
        
        print("✓ State loaded correctly with all session fields")
        
    finally:
        # Cleanup
        if temp_path.exists():
            os.unlink(temp_path)


def run_all_tests():
    """Run all Phase 1-3 tests."""
    print("=" * 60)
    print("PHASE 1-3 FOUNDATION TESTS")
    print("=" * 60)
    
    try:
        # Phase 1: Configuration
        test_time_format_validation()
        test_time_parsing()
        test_timezone_validation()
        test_schedule_validation()
        test_profile_validation()
        
        # Phase 2: Scheduler
        test_scheduler_basic()
        test_scheduler_midnight_crossing()
        test_scheduler_next_switch()
        
        # Phase 3: Session State
        test_session_state_reset()
        test_bot_state_persistence()
        
        print("\n" + "=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60)
        print("\nPhases 1-3 implementation complete:")
        print("  ✓ Configuration schema with validation")
        print("  ✓ Timezone-aware scheduler (America/New_York)")
        print("  ✓ Session state management with reset logic")
        print("\nReady for Phase 4: Strategy Factory")
        
        return True
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n✗ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
