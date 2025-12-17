"""
Health checker for Helius OHLC and Jupiter candle sources.
Implements periodic health probes and deterministic source switching.
"""
from dataclasses import dataclass
from typing import Optional, Callable
import time


@dataclass
class HealthState:
    active_candles_source: str  # "helius" or "jupiter"
    helius_ok: bool
    jupiter_ok: bool
    consecutive_helius_failures: int
    consecutive_jupiter_failures: int
    consecutive_helius_successes: int
    last_check_ts: float
    last_helius_latency_ms: Optional[int]
    last_jupiter_latency_ms: Optional[int]


class HealthChecker:
    """
    Periodic health checker for candle data sources.
    
    Probes Helius OHLC and Jupiter endpoints and switches active source
    based on consecutive failures/successes.
    """
    
    def __init__(self, 
                 settings: dict,
                 logger,
                 helius_client=None,
                 jupiter_client=None,
                 time_fn: Optional[Callable[[], float]] = None):
        self.settings = settings
        self.logger = logger
        self.helius_client = helius_client
        self.jupiter_client = jupiter_client
        self.time_fn = time_fn or time.time
        
        # Extract config with defaults
        ds_cfg = settings.get('data_sources', {})
        self.primary_candles = ds_cfg.get('primary_candles', 'helius')
        self.fallback_candles = ds_cfg.get('fallback_candles', 'jupiter')
        self.interval_seconds = ds_cfg.get('healthcheck_interval_seconds', 60)
        self.max_failures = ds_cfg.get('max_consecutive_source_failures', 3)
        self.recovery_successes = ds_cfg.get('recovery_successes_to_restore', 2)
        self.sticky_fallback = ds_cfg.get('sticky_fallback', True)
        
        # Initialize state
        self.state = HealthState(
            active_candles_source=self.primary_candles,
            helius_ok=True,
            jupiter_ok=True,
            consecutive_helius_failures=0,
            consecutive_jupiter_failures=0,
            consecutive_helius_successes=0,
            last_check_ts=0.0,
            last_helius_latency_ms=None,
            last_jupiter_latency_ms=None
        )
    
    def maybe_check(self, now_ts: Optional[float] = None) -> HealthState:
        """Run health check only if interval has elapsed since last check."""
        if now_ts is None:
            now_ts = self.time_fn()
        
        elapsed = now_ts - self.state.last_check_ts
        if elapsed < self.interval_seconds:
            return self.state
        
        return self.force_check(now_ts)
    
    def force_check(self, now_ts: Optional[float] = None) -> HealthState:
        """Force immediate health check regardless of interval."""
        if now_ts is None:
            now_ts = self.time_fn()
        
        # Probe Helius
        helius_ok, helius_latency_ms, helius_error = self._probe_helius()
        
        # Probe Jupiter
        jupiter_ok, jupiter_latency_ms, jupiter_error = self._probe_jupiter()
        
        # Update consecutive counters
        if helius_ok:
            self.state.consecutive_helius_failures = 0
            self.state.consecutive_helius_successes += 1
        else:
            self.state.consecutive_helius_failures += 1
            self.state.consecutive_helius_successes = 0
        
        if jupiter_ok:
            self.state.consecutive_jupiter_failures = 0
        else:
            self.state.consecutive_jupiter_failures += 1
        
        # Update state
        self.state.helius_ok = helius_ok
        self.state.jupiter_ok = jupiter_ok
        self.state.last_helius_latency_ms = helius_latency_ms
        self.state.last_jupiter_latency_ms = jupiter_latency_ms
        self.state.last_check_ts = now_ts
        
        # Log health check results
        self.logger.log_event(
            event_type='HEALTHCHECK_RESULT',
            details={
                'source': 'helius',
                'ok': helius_ok,
                'latency_ms': helius_latency_ms,
                'error': helius_error,
                'consecutive_failures': self.state.consecutive_helius_failures,
                'active_candles_source': self.state.active_candles_source
            }
        )
        
        self.logger.log_event(
            event_type='HEALTHCHECK_RESULT',
            details={
                'source': 'jupiter',
                'ok': jupiter_ok,
                'latency_ms': jupiter_latency_ms,
                'error': jupiter_error,
                'consecutive_failures': self.state.consecutive_jupiter_failures,
                'active_candles_source': self.state.active_candles_source
            }
        )
        
        # Apply switching logic
        self._apply_switching_logic(now_ts)
        
        return self.state
    
    def _apply_switching_logic(self, now_ts: float):
        """Deterministic source switching based on consecutive failures/successes."""
        current_source = self.state.active_candles_source
        
        # Switch from primary to fallback if failures exceed threshold
        if current_source == 'helius' and self.state.consecutive_helius_failures >= self.max_failures:
            self.state.active_candles_source = 'jupiter'
            self.logger.log_event(
                event_type='DATA_SOURCE_SWITCH',
                details={
                    'from_source': 'helius',
                    'to_source': 'jupiter',
                    'reason': 'max_failures_exceeded',
                    'helius_failures': self.state.consecutive_helius_failures,
                    'ts': now_ts
                }
            )
        
        # Recovery: switch back to primary if sticky_fallback is false and successes meet threshold
        if (not self.sticky_fallback and 
            current_source == 'jupiter' and 
            self.state.consecutive_helius_successes >= self.recovery_successes):
            self.state.active_candles_source = 'helius'
            self.logger.log_event(
                event_type='DATA_SOURCE_RECOVERY',
                details={
                    'from_source': 'jupiter',
                    'to_source': 'helius',
                    'reason': 'recovered',
                    'helius_successes': self.state.consecutive_helius_successes,
                    'ts': now_ts
                }
            )
    
    def _probe_helius(self) -> tuple[bool, Optional[int], Optional[str]]:
        """
        Probe Helius OHLC endpoint with minimal request.
        Returns: (ok: bool, latency_ms: int|None, error: str|None)
        """
        if not self.helius_client:
            return False, None, 'no_helius_client'
        
        try:
            helius_cfg = self.settings.get('helius', {})
            ohlc_url = helius_cfg.get('ohlc_url')
            api_key = helius_cfg.get('api_key')
            
            if not ohlc_url or not api_key:
                return False, None, 'missing_config'
            
            import httpx
            start = self.time_fn()
            
            # Minimal probe: request 1 candle for SOL/USDC
            params = {'symbol': 'SOL', 'vs': 'USDC', 'limit': 1}
            headers = {'x-api-key': api_key}
            
            with httpx.Client(timeout=5) as client:
                r = client.get(ohlc_url, params=params, headers=headers)
                latency_ms = int((self.time_fn() - start) * 1000)
                
                if r.status_code != 200:
                    return False, latency_ms, f'http_{r.status_code}'
                
                data = r.json()
                # Check for candles in response
                candles = None
                if isinstance(data, dict):
                    if 'candles' in data:
                        candles = data.get('candles')
                    elif 'data' in data and isinstance(data['data'], dict):
                        candles = data['data'].get('candles')
                
                if candles and isinstance(candles, list) and len(candles) >= 1:
                    return True, latency_ms, None
                
                return False, latency_ms, 'no_candles_in_response'
        
        except Exception as e:
            # Sanitize error message
            error_str = str(e)[:100]
            return False, None, error_str
    
    def _probe_jupiter(self) -> tuple[bool, Optional[int], Optional[str]]:
        """
        Probe Jupiter price endpoint with minimal request.
        Returns: (ok: bool, latency_ms: int|None, error: str|None)
        """
        if not self.jupiter_client:
            return False, None, 'no_jupiter_client'
        
        try:
            # Use SOL mint as probe
            sol_mint = 'So11111111111111111111111111111111111111112'
            usdc_mint = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
            
            start = self.time_fn()
            price = self.jupiter_client.get_price(sol_mint, vs_mint=usdc_mint)
            latency_ms = int((self.time_fn() - start) * 1000)
            
            if price is not None and isinstance(price, (int, float)) and price > 0:
                return True, latency_ms, None
            
            return False, latency_ms, 'invalid_price_response'
        
        except Exception as e:
            error_str = str(e)[:100]
            return False, None, error_str
