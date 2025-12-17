"""
Candle provider utilities.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Candle:
    start_ts: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class CandleProvider:
    """Simple candle boundary helpers. Does not store full history; callers manage persistence.

    Methods:
    - get_candle_boundary(ts, timeframe_seconds) -> int
    - is_new_candle(prev_boundary, ts, timeframe_seconds) -> bool
    - get_candle_close(prices_list) -> float

    A production provider will call `JupiterClient.get_price` or a time-series store; here we
    provide utilities used by the RSI indicator.
    """

    @staticmethod
    def get_candle_boundary(ts: Optional[int] = None, timeframe_seconds: int = 60) -> int:
        """Return the timestamp (unix seconds) of the candle boundary containing `ts`.
        If `ts` is None, use now UTC.
        """
        if ts is None:
            ts = int(datetime.now(timezone.utc).timestamp())
        # floor division
        return (ts // timeframe_seconds) * timeframe_seconds

    @staticmethod
    def is_new_candle(prev_boundary: Optional[int], ts: Optional[int] = None, timeframe_seconds: int = 60) -> bool:
        """Return True if `ts` falls into a different candle than `prev_boundary`.
        If `prev_boundary` is None, treat as new candle.
        """
        if prev_boundary is None:
            return True
        return CandleProvider.get_candle_boundary(ts, timeframe_seconds) != prev_boundary

    @staticmethod
    def get_candle_close(price_samples: list) -> Optional[float]:
        """Return the close price from a list of price samples for a candle.
        If the list is empty, return None.
        Caller should ensure list ordering (we treat last sample as close).
        """
        if not price_samples:
            return None
        return float(price_samples[-1])


def fetch_recent_closes(symbol: str, base: str = 'USDC', limit: int = 100, token_map: Optional[dict] = None, jupiter=None, helius_cfg: Optional[dict] = None, active_source: str = 'helius') -> list:
    """
    Fetch recent close prices for `symbol` denominated in `base`.
    
    The `active_source` parameter (from HealthChecker) determines which source to use:
      - 'helius': use Helius OHLC endpoint only (if configured)
      - 'jupiter': use Jupiter polling only
    
    Priority (based on active_source):
      1. If active_source == 'helius' and `helius_cfg` provided with `ohlc_url` + `api_key`, call Helius endpoint
      2. If active_source == 'jupiter' or Helius fetch fails, use Jupiter polling (if `jupiter` client provided)
      3. Otherwise return a repeated placeholder list of `1.0` values

    The Helius endpoint format is vendor-specific; this function attempts to read common shapes:
      - {"candles": [[ts, open, high, low, close, vol], ...]}
      - or {"data": {"candles": [...]}}
    """
    import time
    import httpx

    prices = []
    
    # Enforce active source decision from HealthChecker
    if active_source == 'helius':
        # 1) Helius / indexer provider
        if helius_cfg and isinstance(helius_cfg, dict):
            ohlc_url = helius_cfg.get('ohlc_url')
            api_key = helius_cfg.get('api_key')
            if ohlc_url and api_key:
                try:
                    params = {
                        'symbol': symbol,
                        'vs': base,
                        'limit': limit
                    }
                    headers = {'x-api-key': api_key}
                    with httpx.Client(timeout=10) as client:
                        r = client.get(ohlc_url, params=params, headers=headers)
                        r.raise_for_status()
                        data = r.json()
                        # try common shapes
                        candles = None
                        if isinstance(data, dict):
                            if 'candles' in data:
                                candles = data.get('candles')
                            elif 'data' in data and isinstance(data['data'], dict) and 'candles' in data['data']:
                                candles = data['data']['candles']
                        if candles and isinstance(candles, list):
                            # extract close prices (assume [ts, o, h, l, c, v] or [o,h,l,c]
                            for c in candles[-limit:]:
                                try:
                                    if isinstance(c, list) and len(c) >= 5:
                                        close = float(c[4])
                                    elif isinstance(c, dict) and 'close' in c:
                                        close = float(c.get('close'))
                                    else:
                                        continue
                                    prices.append(close)
                                except Exception:
                                    continue
                            if prices:
                                return prices
                except Exception:
                    prices = []
    
    # 2) Jupiter polling (either active_source='jupiter' or helius failed and fallback allowed)
    # Note: HealthChecker owns switching decisions, so we respect active_source strictly
    # If active_source='helius' and helius fails, we return placeholder (health checker will switch next cycle)
    # If active_source='jupiter', use Jupiter
    if active_source == 'jupiter':
        if jupiter is not None and token_map is not None:
            base_mint = token_map.get(base, {}).get('mint')
            symbol_mint = token_map.get(symbol, {}).get('mint')
            if symbol_mint and base_mint:
                for _ in range(limit):
                    try:
                        p = jupiter.get_price(symbol_mint, vs_mint=base_mint)
                        if p is None:
                            break
                        prices.append(float(p))
                    except Exception:
                        break
                    time.sleep(0.05)

    # 3) last-resort placeholder
    if not prices:
        return [1.0] * limit
    return prices
