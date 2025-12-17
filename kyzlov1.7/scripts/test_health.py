"""
Unit tests for the health check system.

Tests verify:
- Switching after N consecutive failures (default 3)
- Sticky fallback mode (remain on fallback even after primary recovers)
- Recovery mode (switch back to primary after consecutive successes)
- Interval respected (no probe spam before interval elapsed)

Uses mocked clients to avoid network calls.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

import time
from unittest.mock import MagicMock, patch
from health import HealthChecker, HealthState


def test_switch_after_n_failures():
    """Test that health checker switches to fallback after max_consecutive_source_failures."""
    print('\n=== Test: Switch after N failures ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 1,
            'max_consecutive_source_failures': 3,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': True
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Mock probes: Helius fails, Jupiter succeeds
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'connection_error')):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 100, None)):
            # Initial state should be helius
            assert checker.state.active_candles_source == 'helius'
            
            # Fail 3 times
            for i in range(3):
                now = time.time() + i * 2  # ensure interval elapsed
                state = checker.force_check(now)
                print(f'  After failure {i+1}: active_source={state.active_candles_source}, helius_failures={state.consecutive_helius_failures}')
            
            # After 3 failures, should switch to jupiter
            assert state.active_candles_source == 'jupiter', f'Expected jupiter, got {state.active_candles_source}'
            assert state.consecutive_helius_failures == 3
            print('  ✓ Switched to jupiter after 3 helius failures')


def test_sticky_fallback():
    """Test that sticky_fallback=True prevents switching back to primary even after recovery."""
    print('\n=== Test: Sticky fallback ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 1,
            'max_consecutive_source_failures': 2,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': True  # key setting
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Fail helius twice to trigger switch
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'timeout')):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            state = checker.force_check(time.time())
            state = checker.force_check(time.time() + 2)
            assert state.active_candles_source == 'jupiter'
            print(f'  After 2 failures: switched to {state.active_candles_source}')
    
    # Now helius recovers (succeeds multiple times)
    with patch.object(checker, '_probe_helius', return_value=(True, 80, None)):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            # Run 5 successful checks with helius working
            for i in range(5):
                state = checker.force_check(time.time() + 10 + i * 2)
                print(f'  Check {i+1} (helius ok): active_source={state.active_candles_source}, helius_successes={state.consecutive_helius_successes}')
            
            # With sticky=True, should remain on jupiter
            assert state.active_candles_source == 'jupiter', f'Expected jupiter (sticky), got {state.active_candles_source}'
            print('  ✓ Remained on jupiter despite helius recovery (sticky mode)')


def test_recovery_mode():
    """Test that sticky_fallback=False allows recovery to primary after consecutive successes."""
    print('\n=== Test: Recovery mode (sticky=False) ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 1,
            'max_consecutive_source_failures': 2,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': False  # allow recovery
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Fail helius twice to switch to jupiter
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'network_error')):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            checker.force_check(time.time())
            state = checker.force_check(time.time() + 2)
            assert state.active_candles_source == 'jupiter'
            print(f'  After 2 failures: switched to {state.active_candles_source}')
    
    # Helius recovers: succeed 2 times (recovery threshold)
    with patch.object(checker, '_probe_helius', return_value=(True, 80, None)):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            state = checker.force_check(time.time() + 10)
            print(f'  Recovery check 1: active_source={state.active_candles_source}, helius_successes={state.consecutive_helius_successes}')
            
            state = checker.force_check(time.time() + 12)
            print(f'  Recovery check 2: active_source={state.active_candles_source}, helius_successes={state.consecutive_helius_successes}')
            
            # After 2 consecutive helius successes, should recover to helius
            assert state.active_candles_source == 'helius', f'Expected helius (recovery), got {state.active_candles_source}'
            assert state.consecutive_helius_successes >= 2
            print('  ✓ Recovered to helius after 2 consecutive successes')


def test_interval_respected():
    """Test that maybe_check() does not probe before interval elapsed."""
    print('\n=== Test: Interval respected ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 10,  # 10 second interval
            'max_consecutive_source_failures': 3,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': True
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Initial force_check to set baseline
    with patch.object(checker, '_probe_helius', return_value=(True, 50, None)) as mock_helius:
        with patch.object(checker, '_probe_jupiter', return_value=(True, 60, None)) as mock_jupiter:
            state = checker.force_check(time.time())
            initial_calls_helius = mock_helius.call_count
            initial_calls_jupiter = mock_jupiter.call_count
            print(f'  Initial check: helius={initial_calls_helius}, jupiter={initial_calls_jupiter}')
            
            # Call maybe_check immediately (within interval) - should not probe
            state = checker.maybe_check(time.time() + 1)
            assert mock_helius.call_count == initial_calls_helius, 'Helius probed before interval elapsed'
            assert mock_jupiter.call_count == initial_calls_jupiter, 'Jupiter probed before interval elapsed'
            print(f'  After 1s (within interval): helius={mock_helius.call_count}, jupiter={mock_jupiter.call_count}')
            print('  ✓ No probes within interval')
            
            # Call maybe_check after interval elapsed - should probe
            state = checker.maybe_check(time.time() + 11)
            assert mock_helius.call_count > initial_calls_helius, 'Helius not probed after interval'
            assert mock_jupiter.call_count > initial_calls_jupiter, 'Jupiter not probed after interval'
            print(f'  After 11s (interval elapsed): helius={mock_helius.call_count}, jupiter={mock_jupiter.call_count}')
            print('  ✓ Probes ran after interval elapsed')


def test_jupiter_failure_handling():
    """Test that jupiter failure when active doesn't cause crash."""
    print('\n=== Test: Jupiter failure handling ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 1,
            'max_consecutive_source_failures': 2,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': True
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Fail helius to switch to jupiter
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'error')):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            checker.force_check(time.time())
            state = checker.force_check(time.time() + 2)
            assert state.active_candles_source == 'jupiter'
            print(f'  Switched to jupiter: {state.active_candles_source}')
    
    # Now jupiter also fails (degraded mode)
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'still_down')):
        with patch.object(checker, '_probe_jupiter', return_value=(False, 0, 'network_error')):
            state = checker.force_check(time.time() + 10)
            # Should remain on jupiter (sticky) but both sources down
            assert state.active_candles_source == 'jupiter'
            assert not state.helius_ok
            assert not state.jupiter_ok
            print(f'  Both sources down: active={state.active_candles_source}, helius_ok={state.helius_ok}, jupiter_ok={state.jupiter_ok}')
            print('  ✓ Handled gracefully without crash')


def test_consecutive_counter_reset():
    """Test that consecutive counters reset properly on state changes."""
    print('\n=== Test: Consecutive counter reset ===')
    
    settings = {
        'helius': {'ohlc_url': 'http://fake.helius', 'api_key': 'test'},
        'data_sources': {
            'primary_candles': 'helius',
            'fallback_candles': 'jupiter',
            'healthcheck_interval_seconds': 1,
            'max_consecutive_source_failures': 3,
            'recovery_successes_to_restore': 2,
            'sticky_fallback': False
        }
    }
    
    logger = MagicMock()
    jupiter_client = MagicMock()
    
    checker = HealthChecker(settings, logger, helius_client=None, jupiter_client=jupiter_client)
    
    # Fail helius twice
    with patch.object(checker, '_probe_helius', return_value=(False, 0, 'error')):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            checker.force_check(time.time())
            state = checker.force_check(time.time() + 2)
            assert state.consecutive_helius_failures == 2
            print(f'  After 2 failures: helius_failures={state.consecutive_helius_failures}')
    
    # Helius succeeds once (should reset failure counter)
    with patch.object(checker, '_probe_helius', return_value=(True, 80, None)):
        with patch.object(checker, '_probe_jupiter', return_value=(True, 50, None)):
            state = checker.force_check(time.time() + 4)
            assert state.consecutive_helius_failures == 0, f'Failure counter not reset: {state.consecutive_helius_failures}'
            assert state.consecutive_helius_successes == 1
            print(f'  After success: helius_failures={state.consecutive_helius_failures}, helius_successes={state.consecutive_helius_successes}')
            print('  ✓ Counters reset correctly')


if __name__ == '__main__':
    print('Running health check system unit tests...\n')
    
    try:
        test_switch_after_n_failures()
        test_sticky_fallback()
        test_recovery_mode()
        test_interval_respected()
        test_jupiter_failure_handling()
        test_consecutive_counter_reset()
        
        print('\n' + '='*50)
        print('All tests passed! ✓')
        print('='*50)
    except AssertionError as e:
        print(f'\n❌ Test failed: {e}')
        sys.exit(1)
    except Exception as e:
        print(f'\n❌ Unexpected error: {e}')
        import traceback
        traceback.print_exc()
        sys.exit(1)
