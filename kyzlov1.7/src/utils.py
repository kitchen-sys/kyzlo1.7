from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any, Optional


def now_ts() -> float:
    """Return current UTC timestamp as float seconds."""
    return time.time()


def now_iso() -> str:
    """Return current UTC time as ISO 8601 string."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def candle_boundary(ts: float, timeframe_seconds: int) -> float:
    """Return start timestamp of the candle containing ts."""
    return (ts // timeframe_seconds) * timeframe_seconds


def next_candle_boundary(ts: float, timeframe_seconds: int) -> float:
    """Return start timestamp of the next candle after ts."""
    return candle_boundary(ts, timeframe_seconds) + timeframe_seconds


def bps_to_pct(bps: float) -> float:
    """Convert basis points to percentage (15 bps -> 0.0015)."""
    return bps / 10000.0


def pct_to_bps(pct: float) -> float:
    """Convert percentage to basis points (0.0015 -> 15)."""
    return pct * 10000.0


def pct_change(old: float, new: float) -> float:
    """Calculate percentage change from old to new."""
    if old == 0:
        return float('inf') if new != 0 else 0.0
    return (new - old) / old


def to_raw(amount: float, decimals: int) -> int:
    """Convert human-readable amount to raw integer."""
    return int(amount * (10 ** decimals))


def from_raw(raw: int, decimals: int) -> float:
    """Convert raw integer to human-readable amount."""
    return raw / (10 ** decimals)


class RetryExhausted(Exception):
    """Raised when all retry attempts fail."""


def get_backoff_delay(attempt: int, backoff_list: list[int]) -> int:
    """Return delay for given attempt number (1-indexed)."""
    if attempt <= 0:
        return 0
    idx = min(attempt - 1, len(backoff_list) - 1)
    return backoff_list[idx]


def safe_get(d: Optional[dict], key: str, default: Any = None) -> Any:
    """Safely get dict value with default."""
    if d is None:
        return default
    return d.get(key, default)


def safe_float(val: Any, default: float = 0.0) -> float:
    """Safely convert to float with default."""
    try:
        return float(val)
    except Exception:
        return default


def safe_int(val: Any, default: int = 0) -> int:
    """Safely convert to int with default."""
    try:
        return int(val)
    except Exception:
        return default


def get_decimals(symbol: str, token_config: dict) -> int:
    """Get decimals for a token symbol."""
    return int(token_config['decimals'][symbol])


def symbol_to_mint(symbol: str, token_config: dict) -> str:
    """Get mint address for a token symbol."""
    return token_config['mints'][symbol]


def mint_to_symbol(mint: str, token_config: dict) -> Optional[str]:
    """Get symbol for a mint address. Returns None if not found."""
    for symbol, m in token_config['mints'].items():
        if m == mint:
            return symbol
    return None
