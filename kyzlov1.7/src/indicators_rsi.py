"""
RSI indicator implementation using Wilder smoothing.

Provides:
- RSICalculator: single-series RSI with Wilder smoothing
- MultiAssetRSI: manager for multiple RSICalculators

API notes:
- RSICalculator.update(price) -> RSIResult when available
- Use small-period config in unit tests to validate behavior quickly
"""
from dataclasses import dataclass
from typing import Optional, Dict


@dataclass
class RSIResult:
    period: int
    rsi: float
    avg_gain: float
    avg_loss: float
    is_ready: bool


class RSICalculator:
    """Wilder RSI calculator.

    Algorithm (Wilder smoothing):
    - Keep a rolling collection of price deltas until we have `period` deltas
    - Initial avg_gain = sum(gains)/period, avg_loss = sum(losses)/period
    - Thereafter: avg_gain = (prev_avg_gain*(period-1) + gain)/period
                 avg_loss = (prev_avg_loss*(period-1) + loss)/period
    - RSI = 100 - (100 / (1 + rs)) where rs = avg_gain / avg_loss (handle avg_loss==0)

    Methods:
    - update(price) -> RSIResult or None until ready
    - reset()
    """

    def __init__(self, period: int = 21):
        if period < 1:
            raise ValueError("period must be >= 1")
        self.period = int(period)
        self._prices = []  # most recent prices for delta computation
        self._deltas = []
        self._avg_gain: Optional[float] = None
        self._avg_loss: Optional[float] = None
        self._last_price: Optional[float] = None
        self._count = 0

    def reset(self):
        self._prices = []
        self._deltas = []
        self._avg_gain = None
        self._avg_loss = None
        self._last_price = None
        self._count = 0

    def update(self, price: float) -> Optional[RSIResult]:
        price = float(price)
        if self._last_price is None:
            self._last_price = price
            self._count = 1
            return None

        delta = price - self._last_price
        self._last_price = price
        gain = max(delta, 0.0)
        loss = max(-delta, 0.0)

        self._deltas.append((gain, loss))
        self._count += 1

        # need period deltas to initialize
        if len(self._deltas) < self.period:
            return None

        if self._avg_gain is None or self._avg_loss is None:
            # initial averages
            sum_gain = sum(g for g, _ in self._deltas[-self.period:])
            sum_loss = sum(l for _, l in self._deltas[-self.period:])
            self._avg_gain = sum_gain / self.period
            self._avg_loss = sum_loss / self.period
        else:
            # Wilder smoothing using only the last delta
            g, l = self._deltas[-1]
            self._avg_gain = (self._avg_gain * (self.period - 1) + g) / self.period
            self._avg_loss = (self._avg_loss * (self.period - 1) + l) / self.period

        # compute RSI
        if self._avg_loss == 0:
            rsi = 100.0
        else:
            rs = self._avg_gain / self._avg_loss
            rsi = 100.0 - (100.0 / (1.0 + rs))

        return RSIResult(period=self.period, rsi=rsi, avg_gain=self._avg_gain, avg_loss=self._avg_loss, is_ready=True)


class MultiAssetRSI:
    """Manage multiple RSI calculators keyed by asset id.

    Example usage:
        m = MultiAssetRSI(period=14)
        res = m.update('SOL', price)
    """

    def __init__(self, period: int = 21):
        self.period = int(period)
        self._map: Dict[str, RSICalculator] = {}

    def get(self, asset: str) -> RSICalculator:
        if asset not in self._map:
            self._map[asset] = RSICalculator(self.period)
        return self._map[asset]

    def update(self, asset: str, price: float) -> Optional[RSIResult]:
        return self.get(asset).update(price)
