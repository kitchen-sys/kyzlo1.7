"""
Timezone-aware scheduler for strategy profile rotation.

Handles:
- America/New_York timezone (with DST)
- Midnight-crossing windows (22:00 → 07:00)
- Profile selection based on current time
- Next switch time calculation
"""
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


class SchedulerError(Exception):
    """Raised when scheduler encounters an error."""
    pass


class Scheduler:
    """
    Time-based profile scheduler.
    
    Determines which strategy profile should be active based on
    the current time in a specific timezone.
    """
    
    def __init__(self, schedule_config: Dict[str, Any]):
        """
        Initialize scheduler with schedule configuration.
        
        Args:
            schedule_config: Dict with 'timezone' and 'switches' keys
        
        Raises:
            SchedulerError: If configuration is invalid
        """
        self.timezone_str = schedule_config.get('timezone')
        if not self.timezone_str:
            raise SchedulerError("schedule.timezone is required")
        
        try:
            self.timezone = ZoneInfo(self.timezone_str)
        except Exception as e:
            raise SchedulerError(f"Invalid timezone '{self.timezone_str}': {e}")
        
        self.switches = schedule_config.get('switches', [])
        if not self.switches:
            raise SchedulerError("schedule.switches cannot be empty")
        
        # Parse and validate switches
        self.parsed_switches = []
        for switch in self.switches:
            from_str = switch.get('from')
            to_str = switch.get('to')
            profile = switch.get('profile')
            
            if not all([from_str, to_str, profile]):
                raise SchedulerError("Each switch must have 'from', 'to', and 'profile'")
            
            from_time = self._parse_time(from_str)
            to_time = self._parse_time(to_str)
            
            self.parsed_switches.append({
                'from': from_time,
                'to': to_time,
                'profile': profile,
                'crosses_midnight': from_time > to_time
            })
    
    def _parse_time(self, time_str: str) -> time:
        """Parse HH:MM string to datetime.time."""
        try:
            hour, minute = map(int, time_str.split(':'))
            return time(hour=hour, minute=minute)
        except Exception as e:
            raise SchedulerError(f"Invalid time format '{time_str}': {e}")
    
    def _time_in_window(self, check_time: time, window_start: time, window_end: time, crosses_midnight: bool) -> bool:
        """
        Check if a time falls within a window.
        
        Args:
            check_time: Time to check
            window_start: Window start time
            window_end: Window end time
            crosses_midnight: True if window crosses midnight (e.g., 22:00 → 07:00)
        
        Returns:
            True if check_time is within the window
        """
        if crosses_midnight:
            # Window like 22:00 → 07:00
            # Active if time >= start OR time < end
            return check_time >= window_start or check_time < window_end
        else:
            # Normal same-day window like 07:00 → 22:00
            # Active if start <= time < end
            return window_start <= check_time < window_end
    
    def get_active_profile(self, current_time: Optional[datetime] = None) -> str:
        """
        Get the active profile for the current time.
        
        Args:
            current_time: Datetime to check (default: now in configured timezone)
        
        Returns:
            Name of the active profile
            
        Raises:
            SchedulerError: If no matching profile found (shouldn't happen with valid config)
        """
        if current_time is None:
            current_time = datetime.now(self.timezone)
        elif current_time.tzinfo is None:
            # If naive datetime provided, localize it to our timezone
            current_time = current_time.replace(tzinfo=self.timezone)
        else:
            # Convert to our timezone
            current_time = current_time.astimezone(self.timezone)
        
        check_time = current_time.time()
        
        # Check each window
        for switch in self.parsed_switches:
            if self._time_in_window(
                check_time,
                switch['from'],
                switch['to'],
                switch['crosses_midnight']
            ):
                return switch['profile']
        
        # This shouldn't happen if windows cover full 24 hours
        raise SchedulerError(
            f"No active profile found for time {check_time} - "
            "windows may not cover full 24 hours"
        )
    
    def get_next_switch_time(self, current_time: Optional[datetime] = None) -> Tuple[datetime, str]:
        """
        Get the next profile switch time and the profile it will switch to.
        
        Args:
            current_time: Datetime to check from (default: now in configured timezone)
        
        Returns:
            Tuple of (switch_datetime, new_profile_name)
        """
        if current_time is None:
            current_time = datetime.now(self.timezone)
        elif current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=self.timezone)
        else:
            current_time = current_time.astimezone(self.timezone)
        
        current_profile = self.get_active_profile(current_time)
        
        # Find the next switch by checking windows
        # We'll check the next 48 hours in 1-minute increments (simple but effective)
        check_dt = current_time + timedelta(minutes=1)
        end_dt = current_time + timedelta(hours=48)
        
        while check_dt < end_dt:
            next_profile = self.get_active_profile(check_dt)
            if next_profile != current_profile:
                # Found the switch point - align to the switch time
                # Find which window we're entering
                for switch in self.parsed_switches:
                    if switch['profile'] == next_profile:
                        # Calculate exact switch time for today or tomorrow
                        switch_time = datetime.combine(
                            check_dt.date(),
                            switch['from']
                        ).replace(tzinfo=self.timezone)
                        
                        # If switch time is in the past, it's tomorrow
                        if switch_time <= current_time:
                            switch_time = datetime.combine(
                                check_dt.date() + timedelta(days=1),
                                switch['from']
                            ).replace(tzinfo=self.timezone)
                        
                        return switch_time, next_profile
                
                # Fallback: return check_dt if we can't find exact switch
                return check_dt, next_profile
            
            check_dt += timedelta(minutes=1)
        
        raise SchedulerError("Could not find next switch time within 48 hours")
    
    def get_current_window_info(self, current_time: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Get detailed info about the current active window.
        
        Args:
            current_time: Datetime to check (default: now in configured timezone)
        
        Returns:
            Dict with window info: profile, from, to, crosses_midnight, next_switch_time, next_profile
        """
        if current_time is None:
            current_time = datetime.now(self.timezone)
        
        active_profile = self.get_active_profile(current_time)
        next_switch, next_profile = self.get_next_switch_time(current_time)
        
        # Find the active window details
        for switch in self.parsed_switches:
            if switch['profile'] == active_profile:
                return {
                    'profile': active_profile,
                    'from': switch['from'].strftime('%H:%M'),
                    'to': switch['to'].strftime('%H:%M'),
                    'crosses_midnight': switch['crosses_midnight'],
                    'next_switch_time': next_switch,
                    'next_profile': next_profile,
                    'current_time': current_time
                }
        
        raise SchedulerError(f"Could not find window for active profile '{active_profile}'")
    
    def format_window_info(self, info: Dict[str, Any]) -> str:
        """Format window info for logging/display."""
        switch_dt = info['next_switch_time']
        time_until = switch_dt - info['current_time']
        hours = int(time_until.total_seconds() // 3600)
        minutes = int((time_until.total_seconds() % 3600) // 60)
        
        return (
            f"Active: {info['profile']} ({info['from']}→{info['to']}) | "
            f"Next: {info['next_profile']} at {switch_dt.strftime('%H:%M %Z')} "
            f"(in {hours}h {minutes}m)"
        )
