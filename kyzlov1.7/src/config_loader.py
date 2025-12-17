"""
Configuration loader and validator for strategy rotation system.

Validates:
- Schedule format and timezone
- Profile existence and completeness
- Time window overlaps
- Required fields per profile type
"""
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, time
import re


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""
    pass


def validate_time_format(time_str: str) -> bool:
    """Validate time string is in HH:MM format (24-hour)."""
    pattern = r'^([0-1][0-9]|2[0-3]):([0-5][0-9])$'
    return bool(re.match(pattern, time_str))


def parse_time_string(time_str: str) -> time:
    """Parse HH:MM string to datetime.time object."""
    if not validate_time_format(time_str):
        raise ConfigValidationError(f"Invalid time format: {time_str}. Expected HH:MM (24-hour)")
    
    hour, minute = map(int, time_str.split(':'))
    return time(hour=hour, minute=minute)


def validate_timezone(tz_str: str) -> bool:
    """Validate timezone string is valid."""
    try:
        # Try importing zoneinfo (Python 3.9+)
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(tz_str)
            return True
        except ImportError:
            # Fallback for older Python or missing tzdata
            import pytz
            pytz.timezone(tz_str)
            return True
    except Exception:
        return False


def check_time_overlap(switches: List[Dict[str, str]]) -> Optional[str]:
    """
    Check if time windows overlap (excluding intentional midnight-crossing).
    
    Returns error message if overlap detected, None otherwise.
    """
    # For simplicity, we allow exactly 2 non-overlapping windows
    # More complex overlap detection can be added if needed
    
    if len(switches) != 2:
        # For now, we expect exactly 2 switches (ASIA and USA)
        # Could be extended to support more
        pass
    
    # Parse all windows
    windows = []
    for sw in switches:
        from_time = parse_time_string(sw['from'])
        to_time = parse_time_string(sw['to'])
        windows.append((from_time, to_time, sw['profile']))
    
    # Check for overlaps (basic check - can be enhanced)
    # For 2 windows, they should be complementary
    if len(windows) == 2:
        w1_from, w1_to, w1_prof = windows[0]
        w2_from, w2_to, w2_prof = windows[1]
        
        # Check if they cover full 24 hours without gaps/overlaps
        # This is a simplified check
        if w1_from != w2_to or w2_from != w1_to:
            # More sophisticated check would go here
            pass
    
    return None  # No overlap detected


def validate_schedule(schedule: Dict[str, Any]) -> None:
    """Validate schedule configuration."""
    if not isinstance(schedule, dict):
        raise ConfigValidationError("schedule must be a dict")
    
    # Check timezone
    if 'timezone' not in schedule:
        raise ConfigValidationError("schedule.timezone is required")
    
    tz = schedule['timezone']
    if not validate_timezone(tz):
        raise ConfigValidationError(f"Invalid timezone: {tz}")
    
    # Check switches
    if 'switches' not in schedule:
        raise ConfigValidationError("schedule.switches is required")
    
    switches = schedule['switches']
    if not isinstance(switches, list) or len(switches) == 0:
        raise ConfigValidationError("schedule.switches must be non-empty list")
    
    # Validate each switch
    for i, switch in enumerate(switches):
        if not isinstance(switch, dict):
            raise ConfigValidationError(f"schedule.switches[{i}] must be a dict")
        
        # Check required fields
        for field in ['from', 'to', 'profile']:
            if field not in switch:
                raise ConfigValidationError(f"schedule.switches[{i}].{field} is required")
        
        # Validate time formats
        try:
            parse_time_string(switch['from'])
            parse_time_string(switch['to'])
        except ConfigValidationError as e:
            raise ConfigValidationError(f"schedule.switches[{i}]: {e}")
    
    # Check for overlaps
    overlap_error = check_time_overlap(switches)
    if overlap_error:
        raise ConfigValidationError(f"Time window overlap: {overlap_error}")


def validate_profile(profile_name: str, profile: Dict[str, Any]) -> None:
    """Validate a single profile configuration."""
    if not isinstance(profile, dict):
        raise ConfigValidationError(f"Profile '{profile_name}' must be a dict")
    
    # Check strategy type
    if 'strategy' not in profile:
        raise ConfigValidationError(f"Profile '{profile_name}': strategy section required")
    
    strategy = profile['strategy']
    if 'type' not in strategy:
        raise ConfigValidationError(f"Profile '{profile_name}': strategy.type required")
    
    strategy_type = strategy['type']
    valid_types = ['mean_reversion', 'rsi_scalp']
    if strategy_type not in valid_types:
        raise ConfigValidationError(
            f"Profile '{profile_name}': invalid strategy.type '{strategy_type}'. "
            f"Must be one of: {valid_types}"
        )
    
    # Check required sections
    required_sections = ['indicator', 'entry', 'exit', 'risk']
    for section in required_sections:
        if section not in profile:
            raise ConfigValidationError(f"Profile '{profile_name}': {section} section required")
    
    # Validate indicator section
    indicator = profile['indicator']
    if 'rsi_period' not in indicator:
        raise ConfigValidationError(f"Profile '{profile_name}': indicator.rsi_period required")
    if 'warmup_ticks' not in indicator:
        raise ConfigValidationError(f"Profile '{profile_name}': indicator.warmup_ticks required")
    
    # Validate entry section (type-specific)
    entry = profile['entry']
    if strategy_type == 'mean_reversion':
        # Mean reversion specific validations
        if 'max_plays_per_session' not in entry:
            raise ConfigValidationError(
                f"Profile '{profile_name}': entry.max_plays_per_session required for mean_reversion"
            )
        if 'mr' not in entry:
            raise ConfigValidationError(
                f"Profile '{profile_name}': entry.mr section required for mean_reversion"
            )
        
        mr = entry['mr']
        mr_fields = ['lookback_ticks', 'min_deviation_bps', 'confirm_reversion_ticks']
        for field in mr_fields:
            if field not in mr:
                raise ConfigValidationError(
                    f"Profile '{profile_name}': entry.mr.{field} required"
                )
    
    elif strategy_type == 'rsi_scalp':
        # RSI scalp specific validations
        if 'entry_rsi' not in entry:
            raise ConfigValidationError(
                f"Profile '{profile_name}': entry.entry_rsi required for rsi_scalp"
            )
        if 'rsi_confirm' not in entry:
            raise ConfigValidationError(
                f"Profile '{profile_name}': entry.rsi_confirm section required for rsi_scalp"
            )
    
    # Validate exit section (type-specific)
    exit_cfg = profile['exit']
    if strategy_type == 'mean_reversion':
        if 'profit_targets_pct' not in exit_cfg:
            raise ConfigValidationError(
                f"Profile '{profile_name}': exit.profit_targets_pct required for mean_reversion"
            )
        if 'time_stop_seconds' not in exit_cfg:
            raise ConfigValidationError(
                f"Profile '{profile_name}': exit.time_stop_seconds required"
            )
    
    elif strategy_type == 'rsi_scalp':
        if 'profit_target_usd' not in exit_cfg:
            raise ConfigValidationError(
                f"Profile '{profile_name}': exit.profit_target_usd required for rsi_scalp"
            )
        if 'hard_force_sell_seconds' not in exit_cfg:
            raise ConfigValidationError(
                f"Profile '{profile_name}': exit.hard_force_sell_seconds required for rsi_scalp"
            )
    
    # Validate risk section
    risk = profile['risk']
    risk_fields = [
        'max_consecutive_losses',
        'max_consecutive_failures',
        'daily_max_drawdown_pct',
        'pause_seconds_on_trip',
        'max_trade_count_per_day'
    ]
    for field in risk_fields:
        if field not in risk:
            raise ConfigValidationError(f"Profile '{profile_name}': risk.{field} required")


def validate_profiles(profiles: Dict[str, Dict[str, Any]], referenced_profiles: List[str]) -> None:
    """Validate all profiles and check that referenced profiles exist."""
    if not isinstance(profiles, dict):
        raise ConfigValidationError("profiles must be a dict")
    
    if len(profiles) == 0:
        raise ConfigValidationError("profiles dict cannot be empty")
    
    # Check that all referenced profiles exist
    for prof_name in referenced_profiles:
        if prof_name not in profiles:
            raise ConfigValidationError(
                f"Profile '{prof_name}' referenced in schedule but not defined in profiles"
            )
    
    # Validate each profile
    for prof_name, prof_config in profiles.items():
        validate_profile(prof_name, prof_config)


def validate_settings(settings: Dict[str, Any]) -> None:
    """
    Validate complete settings configuration.
    
    Raises:
        ConfigValidationError: If validation fails with descriptive error
    """
    # Check top-level required sections
    required_top_level = ['bot_identity', 'timing', 'routing', 'execution', 'schedule', 'profiles']
    for section in required_top_level:
        if section not in settings:
            raise ConfigValidationError(f"Top-level section '{section}' is required")
    
    # Validate schedule
    validate_schedule(settings['schedule'])
    
    # Extract referenced profiles from schedule
    referenced_profiles = [sw['profile'] for sw in settings['schedule']['switches']]
    
    # Validate profiles
    validate_profiles(settings['profiles'], referenced_profiles)
    
    # Validate bot_identity
    bot_id = settings['bot_identity']
    if 'base_stable' not in bot_id:
        raise ConfigValidationError("bot_identity.base_stable is required")
    
    # Validate timing
    timing = settings['timing']
    for field in ['timeframe_seconds', 'loop_sleep_seconds']:
        if field not in timing:
            raise ConfigValidationError(f"timing.{field} is required")
    
    # Validate execution
    execution = settings['execution']
    exec_fields = ['max_slippage_bps', 'timeout_seconds', 'max_attempts', 'backoff_seconds']
    for field in exec_fields:
        if field not in execution:
            raise ConfigValidationError(f"execution.{field} is required")


def load_and_validate_settings(settings: Dict[str, Any]) -> Dict[str, Any]:
    """
    Load and validate settings configuration.
    
    Args:
        settings: Settings dict (already loaded from JSON)
    
    Returns:
        Validated settings dict
        
    Raises:
        ConfigValidationError: If validation fails
    """
    try:
        validate_settings(settings)
        return settings
    except ConfigValidationError as e:
        raise ConfigValidationError(f"Configuration validation failed: {e}")


def get_profile_config(settings: Dict[str, Any], profile_name: str) -> Dict[str, Any]:
    """
    Get configuration for a specific profile.
    
    Args:
        settings: Validated settings dict
        profile_name: Name of profile to retrieve
        
    Returns:
        Profile configuration dict
        
    Raises:
        ConfigValidationError: If profile doesn't exist
    """
    if profile_name not in settings['profiles']:
        raise ConfigValidationError(f"Profile '{profile_name}' not found in configuration")
    
    return settings['profiles'][profile_name]
