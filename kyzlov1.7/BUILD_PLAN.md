# Solana DEX RSI Mean Reversion Bot - Build Plan

## System Overview

A single-strategy DEX bot for Solana that trades an 8-coin universe using RSI(21) mean reversion, executes via Jupiter aggregator with multi-hop routing, and maintains all PnL measurement in a base stable (USDC or USDT).

---

## Token Universe

### Base Stables
| Symbol | Role |
|--------|------|
| USDC | Base stable option A |
| USDT | Base stable option B |

### Tier A - Lower Friction (max_slippage_bps: 30, min_edge_bps: 8)
| Symbol | Description |
|--------|-------------|
| SOL | Network beta, deepest liquidity |
| JUP | Core target, active flow |
| JTO | Liquid ecosystem token |
| PYTH | Established ecosystem token |

### Tier B - Higher Friction (max_slippage_bps: 50, min_edge_bps: 15)
| Symbol | Description |
|--------|-------------|
| BONK | High volume meme, tighter caps |
| WIF | Liquid meme, volatile |

---

## Directory Structure

```
bot/
├── config/
│   ├── settings.json
│   └── tokens.json
├── src/
│   ├── __init__.py
│   ├── cli.py
│   ├── run.py
│   ├── strategy_rsi_mr.py
│   ├── indicators_rsi.py
│   ├── candles.py
│   ├── routes.py
│   ├── dex.py
│   ├── execution.py
│   ├── wallet.py
│   ├── risk.py
│   ├── state.py
│   ├── logger.py
│   └── utils.py
├── data/
│   ├── state.json
│   └── logs/
│       ├── events.jsonl
│       ├── trades.jsonl
│       ├── quotes.jsonl
│       └── errors.jsonl
└── scripts/
    └── run.sh
```

---

# PHASE 1: Configuration Layer

## Phase 1.1: Token Configuration

**File:** `config/tokens.json`

**Required Fields:**
```json
{
  "tokens": ["USDC", "USDT", "SOL", "JUP", "BONK", "WIF", "JTO", "PYTH"],
  "mints": {
    "USDC": "<mint_address>",
    "USDT": "<mint_address>",
    "SOL": "So11111111111111111111111111111111111111112",
    "JUP": "<mint_address>",
    "BONK": "<mint_address>",
    "WIF": "<mint_address>",
    "JTO": "<mint_address>",
    "PYTH": "<mint_address>"
  },
  "decimals": {
    "USDC": 6,
    "USDT": 6,
    "SOL": 9,
    "JUP": 6,
    "BONK": 5,
    "WIF": 6,
    "JTO": 9,
    "PYTH": 6
  },
  "stables": ["USDC", "USDT"],
  "tiers": {
    "A": ["SOL", "JUP", "JTO", "PYTH"],
    "B": ["BONK", "WIF"]
  },
  "tier_config": {
    "A": {"max_slippage_bps": 30, "min_edge_bps": 8},
    "B": {"max_slippage_bps": 50, "min_edge_bps": 15}
  },
  "routing_hubs": ["USDC", "USDT", "SOL"]
}
```

**Validation Rules:**
- All 8 tokens must have valid Solana mint addresses (base58, 32-44 chars)
- Decimals must be integers 0-18
- Stables array must contain exactly USDC and USDT
- All tradable tokens must appear in exactly one tier

---

## Phase 1.2: Settings Configuration

**File:** `config/settings.json`

**Required Fields:**
```json
{
  "bot_identity": {
    "wallet_name": "walletA",
    "base_stable": "USDC"
  },
  "timing": {
    "timeframe_seconds": 300,
    "loop_sleep_seconds": 10,
    "quote_refresh_seconds": 20
  },
  "indicator": {
    "rsi_period": 21,
    "warmup_ticks": 63
  },
  "entry": {
    "entry_rsi": 28,
    "max_open_positions": 1,
    "min_expected_edge_bps": 8
  },
  "exit": {
    "tp1_window_seconds": 1800,
    "tp1_pct": 0.002,
    "tp2_pct": 0.003,
    "time_stop_seconds": 3600
  },
  "routing": {
    "max_hops": 3,
    "prefer_fewer_hops_if_within_bps": 5,
    "stable_deviation_guard_bps": 20
  },
  "execution": {
    "max_slippage_bps": 30,
    "timeout_seconds": 30,
    "max_attempts": 4,
    "backoff_seconds": [1, 2, 4, 8]
  },
  "risk": {
    "max_consecutive_losses": 3,
    "max_consecutive_failures": 3,
    "daily_max_drawdown_pct": 5.0,
    "pause_seconds_on_trip": 3600,
    "max_trade_count_per_day": 50
  }
}
```

**Validation Rules:**
- timeframe_seconds must be one of: 60, 300, 900, 3600
- warmup_ticks must equal 3 × rsi_period
- entry_rsi must be in range 20-35
- tp1_pct < tp2_pct
- tp1_window_seconds < time_stop_seconds
- backoff_seconds array length must equal max_attempts

---

# PHASE 2: Core Utilities

## Phase 2.1: Utils Module

**File:** `src/utils.py`

**Required Functions:**

```python
# Time helpers
def now_ts() -> float:
    """Return current UTC timestamp as float seconds."""

def now_iso() -> str:
    """Return current UTC time as ISO 8601 string."""

def candle_boundary(ts: float, timeframe_seconds: int) -> float:
    """Return start timestamp of the candle containing ts."""

def next_candle_boundary(ts: float, timeframe_seconds: int) -> float:
    """Return start timestamp of the next candle after ts."""

# Math helpers
def bps_to_pct(bps: float) -> float:
    """Convert basis points to percentage (15 bps -> 0.0015)."""

def pct_to_bps(pct: float) -> float:
    """Convert percentage to basis points (0.0015 -> 15)."""

def pct_change(old: float, new: float) -> float:
    """Calculate percentage change from old to new."""

# Token conversion
def to_raw(amount: float, decimals: int) -> int:
    """Convert human-readable amount to raw integer."""

def from_raw(raw: int, decimals: int) -> float:
    """Convert raw integer to human-readable amount."""

# Retry backoff
class RetryExhausted(Exception):
    """Raised when all retry attempts fail."""

def get_backoff_delay(attempt: int, backoff_list: list[int]) -> int:
    """Return delay for given attempt number (1-indexed)."""

# Safe accessors
def safe_get(d: dict, key: str, default=None):
    """Safely get dict value with default."""

def safe_float(val, default: float = 0.0) -> float:
    """Safely convert to float with default."""

def safe_int(val, default: int = 0) -> int:
    """Safely convert to int with default."""
```

---

## Phase 2.2: Logger Module

**File:** `src/logger.py`

**Required Classes:**

```python
class BotLogger:
    """Structured JSONL logging with separate streams."""
    
    def __init__(self, log_dir: Path):
        """Initialize logger with log directory path."""
    
    # Quote logging
    def log_quote(self, 
                  pair: str,
                  path: list[str],
                  hops: int,
                  expected_out: float,
                  min_out: float,
                  slippage_bps: float,
                  price_impact_bps: float | None = None) -> None:
        """Log quote to quotes.jsonl."""
    
    # Trade logging
    def log_trade(self,
                  action: str,  # "BUY" | "SELL"
                  base_stable: str,
                  asset: str,
                  entry_time: float | None,
                  exit_time: float | None,
                  entry_cost_base: float,
                  exit_base_out: float | None,
                  pnl_pct: float | None,
                  path_used: list[str],
                  attempts: int,
                  tx_signature: str,
                  status: str) -> None:
        """Log trade to trades.jsonl."""
    
    # Event logging
    def log_event(self,
                  event_type: str,  # NAV_CHECKPOINT | KILL_SWITCH_TRIP | PAUSE_END | STARTUP | SHUTDOWN
                  nav_base: float | None = None,
                  reason: str | None = None,
                  details: dict | None = None) -> None:
        """Log event to events.jsonl."""
    
    # Error logging
    def log_error(self,
                  context: str,
                  attempt: int | None,
                  error_code: str | None,
                  error_message: str,
                  tx_signature: str | None = None) -> None:
        """Log error to errors.jsonl."""
```

**JSONL Format Specifications:**

quotes.jsonl:
```json
{"ts": "2024-01-15T10:30:00Z", "pair": "USDC->JUP", "path": ["USDC", "JUP"], "hops": 1, "expected_out": 123.45, "min_out": 122.22, "slippage_bps": 30, "price_impact_bps": 5}
```

trades.jsonl:
```json
{"ts": "2024-01-15T10:30:00Z", "action": "BUY", "base_stable": "USDC", "asset": "JUP", "entry_time": 1705315800.0, "exit_time": null, "entry_cost_base": 100.0, "exit_base_out": null, "pnl_pct": null, "path_used": ["USDC", "JUP"], "attempts": 1, "tx_signature": "abc123", "status": "FILLED"}
```

events.jsonl:
```json
{"ts": "2024-01-15T10:30:00Z", "event_type": "NAV_CHECKPOINT", "nav_base": 1050.25, "reason": null, "details": null}
```

errors.jsonl:
```json
{"ts": "2024-01-15T10:30:00Z", "context": "execution.send_swap", "attempt": 2, "error_code": "TIMEOUT", "error_message": "Transaction confirmation timeout after 30s", "tx_signature": "xyz789"}
```

---

## Phase 2.3: State Module

**File:** `src/state.py`

**Required Data Structures:**

```python
from dataclasses import dataclass, field, asdict
from typing import Optional
from pathlib import Path
import json

@dataclass
class RSIStreamState:
    """Per-asset RSI calculation state."""
    symbol: str
    last_close: Optional[float] = None
    avg_gain: float = 0.0
    avg_loss: float = 0.0
    tick_count: int = 0
    initialized: bool = False
    last_rsi: Optional[float] = None

@dataclass
class PositionState:
    """Current position state."""
    in_position: bool = False
    position_asset: Optional[str] = None
    entry_time: Optional[float] = None
    entry_cost_base: float = 0.0
    position_qty: float = 0.0
    entry_tx: Optional[str] = None

@dataclass
class CounterState:
    """Performance and safety counters."""
    consecutive_losses: int = 0
    consecutive_failures: int = 0
    daily_trade_count: int = 0
    daily_pnl_base: float = 0.0
    last_nav_base: float = 0.0
    last_nav_checkpoint: Optional[float] = None
    day_start_nav: float = 0.0

@dataclass
class KillSwitchState:
    """Kill switch and pause state."""
    active: bool = False
    reason: Optional[str] = None
    paused_until: Optional[float] = None

@dataclass
class BotState:
    """Complete bot state."""
    base_stable: str = "USDC"
    global_tick_count: int = 0
    rsi_streams: dict[str, RSIStreamState] = field(default_factory=dict)
    position: PositionState = field(default_factory=PositionState)
    counters: CounterState = field(default_factory=CounterState)
    kill_switch: KillSwitchState = field(default_factory=KillSwitchState)

class StateManager:
    """Persistent state management with atomic writes."""
    
    def __init__(self, state_path: Path):
        """Initialize with path to state.json."""
    
    def load(self) -> BotState:
        """Load state from disk. Return fresh state if file missing."""
    
    def save(self, state: BotState) -> None:
        """Atomically save state to disk (write to temp, then rename)."""
    
    def get_rsi_stream(self, symbol: str) -> RSIStreamState:
        """Get or create RSI stream for symbol."""
    
    def update_rsi_stream(self, symbol: str, stream: RSIStreamState) -> None:
        """Update RSI stream for symbol."""
```

**State File Format (state.json):**
```json
{
  "base_stable": "USDC",
  "global_tick_count": 145,
  "rsi_streams": {
    "SOL": {"symbol": "SOL", "last_close": 145.23, "avg_gain": 0.52, "avg_loss": 0.48, "tick_count": 145, "initialized": true, "last_rsi": 42.5},
    "JUP": {"symbol": "JUP", "last_close": 1.23, "avg_gain": 0.03, "avg_loss": 0.04, "tick_count": 145, "initialized": true, "last_rsi": 38.2}
  },
  "position": {
    "in_position": false,
    "position_asset": null,
    "entry_time": null,
    "entry_cost_base": 0.0,
    "position_qty": 0.0,
    "entry_tx": null
  },
  "counters": {
    "consecutive_losses": 0,
    "consecutive_failures": 0,
    "daily_trade_count": 3,
    "daily_pnl_base": 2.45,
    "last_nav_base": 1002.45,
    "last_nav_checkpoint": 1705315800.0,
    "day_start_nav": 1000.0
  },
  "kill_switch": {
    "active": false,
    "reason": null,
    "paused_until": null
  }
}
```

**Atomic Write Implementation:**
```python
def save(self, state: BotState) -> None:
    temp_path = self.state_path.with_suffix('.tmp')
    with open(temp_path, 'w') as f:
        json.dump(asdict(state), f, indent=2)
    temp_path.rename(self.state_path)  # Atomic on POSIX
```

---

# PHASE 3: Wallet and Network Layer

## Phase 3.1: Wallet Module

**File:** `src/wallet.py`

**Required Classes:**

```python
from dataclasses import dataclass
from pathlib import Path
import json

@dataclass
class TokenBalance:
    """Token balance information."""
    symbol: str
    mint: str
    raw_amount: int
    decimals: int
    ui_amount: float

class SolanaWallet:
    """Solana wallet operations."""
    
    def __init__(self, 
                 keypair_path: Path | None = None,
                 private_key_env: str | None = None,
                 rpc_url: str = "https://api.mainnet-beta.solana.com"):
        """
        Initialize wallet from file or environment variable.
        
        Args:
            keypair_path: Path to Solana CLI keypair JSON file
            private_key_env: Environment variable name containing base58 private key
            rpc_url: Solana RPC endpoint URL
        """
    
    @property
    def pubkey(self) -> str:
        """Return wallet public key as base58 string."""
    
    def get_sol_balance(self) -> float:
        """Get SOL balance in human-readable format."""
    
    def get_token_balance(self, mint: str) -> TokenBalance:
        """Get SPL token balance for given mint."""
    
    def get_all_token_balances(self, mints: dict[str, str]) -> dict[str, TokenBalance]:
        """Get balances for all tokens in mints dict {symbol: mint}."""
    
    def sign_transaction(self, tx_bytes: bytes) -> bytes:
        """Sign a serialized transaction."""
    
    def send_raw_transaction(self, signed_tx: bytes) -> str:
        """Send signed transaction, return signature."""
    
    def confirm_transaction(self, signature: str, timeout_seconds: int = 30) -> bool:
        """Poll for transaction confirmation. Return True if confirmed."""
    
    def compute_nav(self, 
                    token_config: dict,
                    base_stable: str,
                    price_getter: callable) -> float:
        """
        Compute total portfolio value in base stable terms.
        
        Args:
            token_config: Token configuration dict
            base_stable: Base stable symbol (USDC or USDT)
            price_getter: Function(symbol) -> price_in_base_stable
        """
```

**RPC Methods Required:**
- `getBalance` - SOL balance
- `getTokenAccountsByOwner` - SPL token accounts
- `sendTransaction` - Submit transaction
- `getSignatureStatuses` - Confirm transaction

---

## Phase 3.2: DEX Module

**File:** `src/dex.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class Quote:
    """Jupiter quote response."""
    input_mint: str
    output_mint: str
    in_amount: int
    out_amount: int
    other_amount_threshold: int  # minOutAmount
    slippage_bps: int
    price_impact_pct: Optional[float]
    route_plan: list[dict]
    context_slot: int
    raw_response: dict

@dataclass
class SwapTransaction:
    """Built swap transaction ready for signing."""
    quote: Quote
    swap_transaction: bytes
    last_valid_block_height: int

class JupiterClient:
    """Jupiter V6 API client."""
    
    QUOTE_API = "https://quote-api.jup.ag/v6/quote"
    SWAP_API = "https://quote-api.jup.ag/v6/swap"
    PRICE_API = "https://api.jup.ag/price/v2"
    
    def __init__(self, wallet_pubkey: str):
        """Initialize with wallet public key for transaction building."""
    
    def get_quote(self,
                  input_mint: str,
                  output_mint: str,
                  amount: int,
                  slippage_bps: int = 30,
                  only_direct_routes: bool = False,
                  max_accounts: int | None = None) -> Quote:
        """
        Get swap quote from Jupiter.
        
        Args:
            input_mint: Input token mint address
            output_mint: Output token mint address  
            amount: Input amount in raw units
            slippage_bps: Slippage tolerance in basis points
            only_direct_routes: If True, only return direct routes
            max_accounts: Maximum accounts in transaction
            
        Raises:
            QuoteError: If quote retrieval fails
        """
    
    def build_swap_transaction(self, quote: Quote) -> SwapTransaction:
        """
        Build swap transaction from quote.
        
        Args:
            quote: Quote from get_quote()
            
        Returns:
            SwapTransaction ready for signing
            
        Raises:
            SwapBuildError: If transaction building fails
        """
    
    def get_price(self, 
                  symbol: str,
                  vs_symbol: str = "USDC",
                  mints: dict[str, str] = None) -> float:
        """
        Get price of symbol in terms of vs_symbol.
        
        Uses Jupiter Price API with quote fallback.
        """
    
    def estimate_round_trip(self,
                            base_mint: str,
                            target_mint: str,
                            amount: int,
                            slippage_bps: int) -> tuple[float, float]:
        """
        Estimate round-trip return: base -> target -> base.
        
        Returns:
            (expected_return_pct, expected_out_base)
        """
```

**Jupiter API Reference:**

Quote Request:
```
GET /v6/quote?inputMint={}&outputMint={}&amount={}&slippageBps={}
```

Quote Response Fields:
- `inAmount`: string (raw input)
- `outAmount`: string (raw output)
- `otherAmountThreshold`: string (min output after slippage)
- `priceImpactPct`: string (price impact percentage)
- `routePlan`: array of route steps
- `contextSlot`: number (slot for transaction)

Swap Request:
```
POST /v6/swap
{
  "quoteResponse": <quote>,
  "userPublicKey": "<wallet_pubkey>",
  "wrapAndUnwrapSol": true,
  "dynamicComputeUnitLimit": true,
  "prioritizationFeeLamports": "auto"
}
```

---

# PHASE 4: Indicators and Candles

## Phase 4.1: Candles Module

**File:** `src/candles.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional
import time

@dataclass 
class Candle:
    """OHLCV candle data."""
    timestamp: float  # Candle open time
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None

class CandleProvider:
    """Provides candle close prices for RSI calculation."""
    
    def __init__(self,
                 dex_client,  # JupiterClient instance
                 token_config: dict,
                 base_stable: str,
                 timeframe_seconds: int = 300):
        """
        Initialize candle provider.
        
        Args:
            dex_client: JupiterClient for price fetching
            token_config: Token configuration dict
            base_stable: Base stable symbol
            timeframe_seconds: Candle timeframe (default 5 minutes)
        """
    
    def get_current_price(self, symbol: str) -> float:
        """
        Get current spot price for symbol in base stable terms.
        
        Uses caching to avoid excessive API calls (30s cache).
        """
    
    def get_candle_close(self, symbol: str) -> float:
        """
        Get the close price for current candle.
        
        For simplicity, uses spot price at call time as close.
        Must be called at consistent intervals (candle boundaries).
        """
    
    def is_new_candle(self, last_processed: float) -> bool:
        """
        Check if we've crossed into a new candle period.
        
        Args:
            last_processed: Timestamp of last processed candle
            
        Returns:
            True if current time is in a new candle period
        """
    
    def get_candle_boundary(self) -> float:
        """Get start timestamp of current candle period."""
    
    def mark_candle_processed(self) -> float:
        """Return current candle boundary (to store as last_processed)."""
```

**Candle Boundary Logic:**
```python
def get_candle_boundary(self) -> float:
    now = time.time()
    return (now // self.timeframe_seconds) * self.timeframe_seconds

def is_new_candle(self, last_processed: float) -> bool:
    current_boundary = self.get_candle_boundary()
    return current_boundary > last_processed
```

---

## Phase 4.2: RSI Indicator Module

**File:** `src/indicators_rsi.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class RSIResult:
    """RSI calculation result."""
    value: Optional[float]  # None if not enough data
    tick_count: int
    initialized: bool
    is_ready: bool  # True if tick_count >= warmup_ticks

class RSICalculator:
    """
    RSI(21) calculator with Wilder smoothing.
    
    Maintains streaming state for efficient updates.
    """
    
    def __init__(self, period: int = 21, warmup_ticks: int = 63):
        """
        Initialize RSI calculator.
        
        Args:
            period: RSI period (default 21)
            warmup_ticks: Minimum ticks before trading allowed (default 63 = 3×21)
        """
        self.period = period
        self.warmup_ticks = warmup_ticks
        
        # State variables
        self.last_close: Optional[float] = None
        self.avg_gain: float = 0.0
        self.avg_loss: float = 0.0
        self.tick_count: int = 0
        self.initialized: bool = False
        
        # For initialization: store first N deltas
        self._init_gains: list[float] = []
        self._init_losses: list[float] = []
    
    def update(self, close: float) -> RSIResult:
        """
        Update RSI with new close price.
        
        Args:
            close: New close price
            
        Returns:
            RSIResult with current RSI value (None if not enough data)
        """
    
    def get_rsi(self) -> Optional[float]:
        """Return current RSI value or None if not initialized."""
    
    def is_ready(self) -> bool:
        """Return True if warmup period complete."""
    
    def load_state(self, state: dict) -> None:
        """Load calculator state from dict (for persistence)."""
    
    def save_state(self) -> dict:
        """Save calculator state to dict (for persistence)."""
```

**RSI Calculation Algorithm:**

```python
def update(self, close: float) -> RSIResult:
    self.tick_count += 1
    
    if self.last_close is None:
        self.last_close = close
        return RSIResult(value=None, tick_count=self.tick_count, 
                        initialized=False, is_ready=False)
    
    # Calculate delta
    delta = close - self.last_close
    gain = max(delta, 0)
    loss = max(-delta, 0)
    self.last_close = close
    
    if not self.initialized:
        # Accumulate for initialization
        self._init_gains.append(gain)
        self._init_losses.append(loss)
        
        # Initialize after period deltas (need period+1 closes)
        if len(self._init_gains) >= self.period:
            self.avg_gain = sum(self._init_gains[:self.period]) / self.period
            self.avg_loss = sum(self._init_losses[:self.period]) / self.period
            self.initialized = True
            self._init_gains = []
            self._init_losses = []
    else:
        # Wilder smoothing update
        self.avg_gain = (self.avg_gain * (self.period - 1) + gain) / self.period
        self.avg_loss = (self.avg_loss * (self.period - 1) + loss) / self.period
    
    rsi_value = self._compute_rsi() if self.initialized else None
    
    return RSIResult(
        value=rsi_value,
        tick_count=self.tick_count,
        initialized=self.initialized,
        is_ready=self.tick_count >= self.warmup_ticks
    )

def _compute_rsi(self) -> float:
    if self.avg_loss == 0:
        return 100.0 if self.avg_gain > 0 else 50.0
    rs = self.avg_gain / self.avg_loss
    return 100.0 - (100.0 / (1.0 + rs))
```

**Multi-Asset RSI Manager:**

```python
class MultiAssetRSI:
    """Manages RSI streams for multiple assets."""
    
    def __init__(self, 
                 symbols: list[str],
                 period: int = 21,
                 warmup_ticks: int = 63):
        """Initialize RSI calculator for each symbol."""
    
    def update_all(self, prices: dict[str, float]) -> dict[str, RSIResult]:
        """
        Update all RSI streams with current prices.
        
        Args:
            prices: Dict of {symbol: close_price}
            
        Returns:
            Dict of {symbol: RSIResult}
        """
    
    def get_eligible_entries(self, 
                            threshold: float = 28.0) -> list[tuple[str, float]]:
        """
        Get symbols with RSI <= threshold, sorted by RSI ascending.
        
        Returns:
            List of (symbol, rsi_value) tuples
        """
    
    def load_state(self, state_manager) -> None:
        """Load all RSI states from state manager."""
    
    def save_state(self, state_manager) -> None:
        """Save all RSI states to state manager."""
```

---

# PHASE 5: Routing Layer

## Phase 5.1: Route Building Module

**File:** `src/routes.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional
from enum import Enum

class RouteType(Enum):
    DIRECT = "direct"
    TWO_HOP = "2-hop"
    THREE_HOP = "3-hop"

@dataclass
class RoutePath:
    """A candidate swap path."""
    path: list[str]  # e.g., ["USDC", "SOL", "JUP"]
    route_type: RouteType
    hops: int

@dataclass
class ScoredRoute:
    """Route with quote and score."""
    path: RoutePath
    expected_out: float
    min_out: float
    slippage_bps: int
    price_impact_pct: Optional[float]
    score: float  # Higher is better

class RouteBuilder:
    """Builds candidate routes for token swaps."""
    
    def __init__(self, 
                 routing_hubs: list[str] = None,
                 max_hops: int = 3):
        """
        Initialize route builder.
        
        Args:
            routing_hubs: Tokens to use as intermediate hops (default: USDC, USDT)
            max_hops: Maximum number of hops (default: 3)
        """
        self.routing_hubs = routing_hubs or ["USDC", "USDT"]
        self.max_hops = max_hops
    
    def build_paths(self, 
                    from_token: str,
                    to_token: str) -> list[RoutePath]:
        """
        Generate all candidate paths from from_token to to_token.
        
        Returns paths in order: direct, 2-hop, 3-hop
        """
    
    def _build_direct(self, from_t: str, to_t: str) -> list[RoutePath]:
        """Build direct path [from -> to]."""
    
    def _build_two_hop(self, from_t: str, to_t: str) -> list[RoutePath]:
        """Build 2-hop paths [from -> hub -> to] for each hub."""
    
    def _build_three_hop(self, from_t: str, to_t: str) -> list[RoutePath]:
        """Build 3-hop paths [from -> hub1 -> hub2 -> to]."""

class RouteScorer:
    """Scores and selects best route."""
    
    def __init__(self,
                 dex_client,
                 token_config: dict,
                 prefer_fewer_hops_bps: int = 5,
                 stable_deviation_guard_bps: int = 20):
        """
        Initialize route scorer.
        
        Args:
            dex_client: JupiterClient instance
            token_config: Token configuration dict
            prefer_fewer_hops_bps: Choose fewer hops if within this bps of best
            stable_deviation_guard_bps: Reject if USDC/USDT rate off by more
        """
    
    def score_routes(self,
                     paths: list[RoutePath],
                     amount: int,
                     slippage_bps: int) -> list[ScoredRoute]:
        """
        Get quotes and score all candidate paths.
        
        Returns:
            List of ScoredRoute sorted by score (best first)
        """
    
    def select_best(self,
                    paths: list[RoutePath],
                    amount: int,
                    slippage_bps: int) -> Optional[ScoredRoute]:
        """
        Select best route considering hop preference.
        
        Returns:
            Best ScoredRoute or None if all fail
        """
    
    def _check_stable_deviation(self, path: list[str]) -> bool:
        """
        Check USDC/USDT legs don't deviate too much from 1:1.
        
        Returns True if path passes guard, False if should reject.
        """
```

**Route Generation Logic:**

```python
def build_paths(self, from_token: str, to_token: str) -> list[RoutePath]:
    paths = []
    
    # Direct: [from -> to]
    paths.append(RoutePath(
        path=[from_token, to_token],
        route_type=RouteType.DIRECT,
        hops=1
    ))
    
    # 2-hop via each hub: [from -> hub -> to]
    for hub in self.routing_hubs:
        if hub not in [from_token, to_token]:
            paths.append(RoutePath(
                path=[from_token, hub, to_token],
                route_type=RouteType.TWO_HOP,
                hops=2
            ))
    
    # 3-hop: [from -> hub1 -> hub2 -> to]
    if self.max_hops >= 3:
        for hub1 in self.routing_hubs:
            for hub2 in self.routing_hubs:
                if hub1 != hub2 and hub1 != from_token and hub2 != to_token:
                    paths.append(RoutePath(
                        path=[from_token, hub1, hub2, to_token],
                        route_type=RouteType.THREE_HOP,
                        hops=3
                    ))
    
    return paths
```

**Route Scoring Logic:**

```python
def select_best(self, paths, amount, slippage_bps) -> Optional[ScoredRoute]:
    scored = self.score_routes(paths, amount, slippage_bps)
    if not scored:
        return None
    
    best = scored[0]
    
    # Check if fewer-hop route is within threshold of best
    for route in scored[1:]:
        if route.path.hops < best.path.hops:
            diff_bps = (best.expected_out - route.expected_out) / best.expected_out * 10000
            if diff_bps <= self.prefer_fewer_hops_bps:
                return route
    
    return best
```

---

## Phase 5.2: Route Cache

**Add to `src/routes.py`:**

```python
from dataclasses import dataclass
from time import time

@dataclass
class CachedRoute:
    """Cached route with expiration."""
    route: ScoredRoute
    cached_at: float
    size_bucket: str  # "small" | "medium" | "large"

class RouteCache:
    """Short-lived route cache."""
    
    def __init__(self, ttl_seconds: int = 20):
        """
        Initialize cache with TTL.
        
        Args:
            ttl_seconds: How long cached routes remain valid
        """
        self.ttl = ttl_seconds
        self._cache: dict[str, CachedRoute] = {}
    
    def _make_key(self, from_t: str, to_t: str, size_bucket: str) -> str:
        """Generate cache key."""
        return f"{from_t}->{to_t}:{size_bucket}"
    
    def _get_size_bucket(self, amount_usd: float) -> str:
        """Classify amount into size bucket."""
        if amount_usd < 100:
            return "small"
        elif amount_usd < 1000:
            return "medium"
        else:
            return "large"
    
    def get(self, from_t: str, to_t: str, amount_usd: float) -> Optional[ScoredRoute]:
        """
        Get cached route if valid.
        
        Returns None if not cached or expired.
        """
    
    def put(self, from_t: str, to_t: str, amount_usd: float, route: ScoredRoute) -> None:
        """Cache a route."""
    
    def invalidate(self, from_t: str = None, to_t: str = None) -> None:
        """
        Invalidate cache entries.
        
        If both None, clear entire cache.
        If from_t provided, clear all routes from that token.
        """
    
    def clear_expired(self) -> None:
        """Remove all expired entries."""
```

---

# PHASE 6: Execution Layer

## Phase 6.1: Execution Module

**File:** `src/execution.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional
from enum import Enum

class ExecutionStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    REJECTED = "rejected"

@dataclass
class ExecutionResult:
    """Result of swap execution."""
    status: ExecutionStatus
    tx_signature: Optional[str]
    attempts: int
    final_out_amount: Optional[int]
    error_message: Optional[str]

class SwapExecutor:
    """Executes swaps with retry logic."""
    
    def __init__(self,
                 wallet,
                 dex_client,
                 logger,
                 max_attempts: int = 4,
                 backoff_seconds: list[int] = None,
                 timeout_seconds: int = 30):
        """
        Initialize executor.
        
        Args:
            wallet: SolanaWallet instance
            dex_client: JupiterClient instance
            logger: BotLogger instance
            max_attempts: Maximum retry attempts
            backoff_seconds: Backoff delays per attempt [1,2,4,8]
            timeout_seconds: Transaction confirmation timeout
        """
    
    def execute_swap(self,
                     input_mint: str,
                     output_mint: str,
                     amount: int,
                     slippage_bps: int,
                     route_scorer: Optional['RouteScorer'] = None) -> ExecutionResult:
        """
        Execute swap with retry on failure.
        
        On each attempt:
        1. Get fresh quote (re-routes if scorer provided)
        2. Build transaction
        3. Sign and send
        4. Wait for confirmation
        5. On failure: log "retrying transaction", backoff, retry
        
        Args:
            input_mint: Input token mint
            output_mint: Output token mint
            amount: Input amount in raw units
            slippage_bps: Slippage tolerance
            route_scorer: Optional RouteScorer for multi-path routing
            
        Returns:
            ExecutionResult with status and details
        """
    
    def _single_attempt(self,
                        input_mint: str,
                        output_mint: str,
                        amount: int,
                        slippage_bps: int) -> tuple[bool, str, Optional[str]]:
        """
        Single swap attempt.
        
        Returns:
            (success, tx_signature_or_empty, error_message_or_none)
        """
```

**Retry Logic Implementation:**

```python
def execute_swap(self, input_mint, output_mint, amount, slippage_bps, 
                 route_scorer=None) -> ExecutionResult:
    
    for attempt in range(1, self.max_attempts + 1):
        try:
            # Fresh quote on each attempt
            quote = self.dex_client.get_quote(
                input_mint=input_mint,
                output_mint=output_mint,
                amount=amount,
                slippage_bps=slippage_bps
            )
            
            # Build transaction
            swap_tx = self.dex_client.build_swap_transaction(quote)
            
            # Sign
            signed = self.wallet.sign_transaction(swap_tx.swap_transaction)
            
            # Send
            signature = self.wallet.send_raw_transaction(signed)
            
            # Confirm
            confirmed = self.wallet.confirm_transaction(
                signature, 
                timeout_seconds=self.timeout_seconds
            )
            
            if confirmed:
                return ExecutionResult(
                    status=ExecutionStatus.SUCCESS,
                    tx_signature=signature,
                    attempts=attempt,
                    final_out_amount=quote.out_amount,
                    error_message=None
                )
            else:
                raise TimeoutError(f"Transaction not confirmed in {self.timeout_seconds}s")
                
        except Exception as e:
            error_msg = str(e)
            
            self.logger.log_error(
                context="execution.swap",
                attempt=attempt,
                error_code="RETRY" if attempt < self.max_attempts else "EXHAUSTED",
                error_message=error_msg
            )
            
            if attempt < self.max_attempts:
                # Log retry message
                delay = self.backoff_seconds[attempt - 1] if self.backoff_seconds else attempt
                print(f"retrying transaction (attempt {attempt}/{self.max_attempts}): {error_msg}")
                time.sleep(delay)
            else:
                return ExecutionResult(
                    status=ExecutionStatus.FAILED,
                    tx_signature=None,
                    attempts=attempt,
                    final_out_amount=None,
                    error_message=error_msg
                )
    
    # Should not reach here
    return ExecutionResult(
        status=ExecutionStatus.FAILED,
        tx_signature=None,
        attempts=self.max_attempts,
        final_out_amount=None,
        error_message="Unexpected execution path"
    )
```

---

## Phase 6.2: Dry Run Executor

**Add to `src/execution.py`:**

```python
class DryRunExecutor:
    """Simulated executor for testing without real transactions."""
    
    def __init__(self,
                 dex_client,
                 logger,
                 simulated_slippage_pct: float = 0.1):
        """
        Initialize dry run executor.
        
        Args:
            dex_client: JupiterClient for quotes
            logger: BotLogger instance
            simulated_slippage_pct: Simulated execution slippage
        """
    
    def execute_swap(self,
                     input_mint: str,
                     output_mint: str,
                     amount: int,
                     slippage_bps: int,
                     route_scorer=None) -> ExecutionResult:
        """
        Simulate swap execution.
        
        Gets real quote but doesn't execute.
        Applies simulated_slippage_pct to expected output.
        """
        quote = self.dex_client.get_quote(
            input_mint=input_mint,
            output_mint=output_mint,
            amount=amount,
            slippage_bps=slippage_bps
        )
        
        # Simulate slippage
        simulated_out = int(quote.out_amount * (1 - self.simulated_slippage_pct / 100))
        
        self.logger.log_trade(
            action="DRY_RUN",
            base_stable="",
            asset="",
            entry_time=None,
            exit_time=None,
            entry_cost_base=amount,
            exit_base_out=simulated_out,
            pnl_pct=None,
            path_used=["simulated"],
            attempts=1,
            tx_signature="DRY_RUN_" + str(int(time.time())),
            status="SIMULATED"
        )
        
        return ExecutionResult(
            status=ExecutionStatus.SUCCESS,
            tx_signature="DRY_RUN_" + str(int(time.time())),
            attempts=1,
            final_out_amount=simulated_out,
            error_message=None
        )
```

---

# PHASE 7: Risk Management

## Phase 7.1: Risk Module

**File:** `src/risk.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional
from enum import Enum

class RiskCheckResult(Enum):
    PASS = "pass"
    REJECT_SLIPPAGE = "reject_slippage"
    REJECT_PRICE_IMPACT = "reject_price_impact"
    REJECT_STALE_QUOTE = "reject_stale_quote"
    REJECT_CONSECUTIVE_LOSSES = "reject_consecutive_losses"
    REJECT_CONSECUTIVE_FAILURES = "reject_consecutive_failures"
    REJECT_DAILY_DRAWDOWN = "reject_daily_drawdown"
    REJECT_PAUSED = "reject_paused"
    REJECT_KILL_SWITCH = "reject_kill_switch"

@dataclass
class RiskDecision:
    """Result of risk check."""
    allowed: bool
    reason: RiskCheckResult
    details: Optional[str] = None

class RiskManager:
    """Risk checks and kill switch management."""
    
    def __init__(self,
                 settings: dict,
                 token_config: dict,
                 state_manager,
                 logger):
        """
        Initialize risk manager.
        
        Args:
            settings: Bot settings dict
            token_config: Token configuration dict
            state_manager: StateManager instance
            logger: BotLogger instance
        """
    
    # Pre-trade checks
    def check_quote_acceptable(self,
                               quote,
                               symbol: str,
                               max_age_seconds: int = 30) -> RiskDecision:
        """
        Check if quote passes risk filters.
        
        Checks:
        - Slippage within tier limits
        - Price impact acceptable
        - Quote not stale
        """
    
    def check_can_open_position(self) -> RiskDecision:
        """
        Check if bot can open new position.
        
        Checks:
        - Not paused
        - Kill switch not active
        - Consecutive losses/failures below limit
        - Within daily trade limit
        """
    
    def check_stable_deviation(self,
                               usdc_to_usdt_rate: float) -> RiskDecision:
        """
        Check USDC/USDT rate is close to 1:1.
        
        Rejects if deviation > stable_deviation_guard_bps.
        """
    
    # Counter updates (call after trade completion)
    def record_trade_result(self, pnl_base: float, pnl_pct: float) -> None:
        """
        Update counters after trade.
        
        If loss: increment consecutive_losses
        If profit: reset consecutive_losses to 0
        Update daily_pnl_base
        """
    
    def record_execution_failure(self) -> None:
        """Increment consecutive_failures counter."""
    
    def record_execution_success(self) -> None:
        """Reset consecutive_failures to 0."""
    
    # Kill switch management
    def check_kill_switch_triggers(self) -> bool:
        """
        Check if kill switch should trip.
        
        Triggers:
        - consecutive_losses >= max_consecutive_losses
        - consecutive_failures >= max_consecutive_failures
        - daily drawdown > daily_max_drawdown_pct (if configured)
        
        Returns True if triggered (and activates pause).
        """
    
    def activate_pause(self, reason: str) -> None:
        """
        Activate trading pause.
        
        Sets paused_until = now + pause_seconds_on_trip
        Logs KILL_SWITCH_TRIP event
        """
    
    def is_paused(self) -> bool:
        """Check if currently paused."""
    
    def clear_pause_if_expired(self) -> bool:
        """
        Clear pause if time expired.
        
        Returns True if pause was cleared.
        """
    
    # Tier-aware helpers
    def get_tier_for_symbol(self, symbol: str) -> str:
        """Return 'A' or 'B' for symbol."""
    
    def get_max_slippage_for_symbol(self, symbol: str) -> int:
        """Return max_slippage_bps for symbol's tier."""
    
    def get_min_edge_for_symbol(self, symbol: str) -> int:
        """Return min_edge_bps for symbol's tier."""
```

**Kill Switch Logic:**

```python
def check_kill_switch_triggers(self) -> bool:
    state = self.state_manager.load()
    
    # Check consecutive losses
    if state.counters.consecutive_losses >= self.settings['risk']['max_consecutive_losses']:
        self.activate_pause(f"consecutive_losses={state.counters.consecutive_losses}")
        return True
    
    # Check consecutive failures
    if state.counters.consecutive_failures >= self.settings['risk']['max_consecutive_failures']:
        self.activate_pause(f"consecutive_failures={state.counters.consecutive_failures}")
        return True
    
    # Check daily drawdown (if configured)
    max_dd = self.settings['risk'].get('daily_max_drawdown_pct')
    if max_dd and state.counters.day_start_nav > 0:
        current_dd = (state.counters.day_start_nav - state.counters.last_nav_base) / state.counters.day_start_nav * 100
        if current_dd > max_dd:
            self.activate_pause(f"daily_drawdown={current_dd:.2f}%")
            return True
    
    return False

def activate_pause(self, reason: str) -> None:
    state = self.state_manager.load()
    state.kill_switch.paused_until = time.time() + self.settings['risk']['pause_seconds_on_trip']
    state.kill_switch.reason = reason
    self.state_manager.save(state)
    
    self.logger.log_event(
        event_type="KILL_SWITCH_TRIP",
        reason=reason,
        details={"paused_until": state.kill_switch.paused_until}
    )
```

---

# PHASE 8: Strategy Layer

## Phase 8.1: RSI Mean Reversion Strategy

**File:** `src/strategy_rsi_mr.py`

**Required Classes:**

```python
from dataclasses import dataclass
from typing import Optional
from enum import Enum

class Signal(Enum):
    HOLD = "hold"
    BUY = "buy"
    SELL = "sell"

@dataclass
class StrategyDecision:
    """Strategy output."""
    signal: Signal
    symbol: Optional[str]  # Target asset for BUY, current asset for SELL
    size_base: Optional[float]  # Amount in base stable terms
    reason: str
    expected_edge_bps: Optional[float] = None

class RSIMeanReversionStrategy:
    """
    RSI(21) mean reversion strategy.
    
    Entry: RSI <= 28, best expected edge among eligible assets
    Exit: TP1 +0.20% (≤30m), TP2 +0.30% (>30m), time stop 60m
    """
    
    def __init__(self,
                 settings: dict,
                 token_config: dict,
                 rsi_manager,  # MultiAssetRSI
                 dex_client,
                 risk_manager,
                 state_manager,
                 logger):
        """Initialize strategy with all dependencies."""
    
    def evaluate(self) -> StrategyDecision:
        """
        Main strategy evaluation.
        
        Returns BUY/SELL/HOLD decision.
        """
    
    # Entry logic
    def _evaluate_entry(self) -> StrategyDecision:
        """
        Evaluate entry conditions when flat.
        
        Steps:
        1. Check warmup complete
        2. Get eligible assets (RSI <= threshold)
        3. For each, estimate round-trip edge
        4. Select best if edge >= min_expected_edge
        """
    
    def _find_best_entry(self) -> Optional[tuple[str, float, float]]:
        """
        Find best entry among eligible assets.
        
        Returns:
            (symbol, expected_edge_bps, size_base) or None
        """
    
    def _estimate_round_trip_edge(self, 
                                   symbol: str,
                                   size_base: float) -> float:
        """
        Estimate conservative round-trip return.
        
        Returns expected edge in basis points.
        """
    
    # Exit logic
    def _evaluate_exit(self) -> StrategyDecision:
        """
        Evaluate exit conditions when in position.
        
        Exit rules (checked in order):
        1. TP1: pnl >= +0.20% AND time <= 30 minutes
        2. TP2: pnl >= +0.30% AND time > 30 minutes  
        3. Time stop: time >= 60 minutes
        """
    
    def _get_current_pnl(self) -> tuple[float, float]:
        """
        Get current unrealized PnL.
        
        Returns:
            (pnl_base, pnl_pct)
        """
    
    # Position sizing
    def _calculate_position_size(self) -> float:
        """
        Calculate position size in base stable.
        
        Default: 95% of available base stable balance.
        """
```

**Entry Logic Implementation:**

```python
def _evaluate_entry(self) -> StrategyDecision:
    state = self.state_manager.load()
    
    # Check warmup
    if state.global_tick_count < self.settings['indicator']['warmup_ticks']:
        return StrategyDecision(
            signal=Signal.HOLD,
            symbol=None,
            size_base=None,
            reason=f"warmup: {state.global_tick_count}/{self.settings['indicator']['warmup_ticks']}"
        )
    
    # Get eligible entries
    eligible = self.rsi_manager.get_eligible_entries(
        threshold=self.settings['entry']['entry_rsi']
    )
    
    if not eligible:
        return StrategyDecision(
            signal=Signal.HOLD,
            symbol=None,
            size_base=None,
            reason="no RSI signals"
        )
    
    # Find best entry
    best = self._find_best_entry(eligible)
    
    if best is None:
        return StrategyDecision(
            signal=Signal.HOLD,
            symbol=None,
            size_base=None,
            reason="no entries meet edge threshold"
        )
    
    symbol, edge_bps, size_base = best
    
    return StrategyDecision(
        signal=Signal.BUY,
        symbol=symbol,
        size_base=size_base,
        reason=f"RSI entry: {symbol}",
        expected_edge_bps=edge_bps
    )

def _find_best_entry(self, eligible: list[tuple[str, float]]) -> Optional[tuple[str, float, float]]:
    size_base = self._calculate_position_size()
    
    best_symbol = None
    best_edge = -float('inf')
    
    for symbol, rsi in eligible:
        min_edge = self.risk_manager.get_min_edge_for_symbol(symbol)
        edge = self._estimate_round_trip_edge(symbol, size_base)
        
        if edge >= min_edge and edge > best_edge:
            best_edge = edge
            best_symbol = symbol
    
    if best_symbol is None:
        return None
    
    return (best_symbol, best_edge, size_base)
```

**Exit Logic Implementation:**

```python
def _evaluate_exit(self) -> StrategyDecision:
    state = self.state_manager.load()
    pos = state.position
    
    pnl_base, pnl_pct = self._get_current_pnl()
    elapsed_seconds = time.time() - pos.entry_time
    
    tp1_window = self.settings['exit']['tp1_window_seconds']
    tp1_pct = self.settings['exit']['tp1_pct']
    tp2_pct = self.settings['exit']['tp2_pct']
    time_stop = self.settings['exit']['time_stop_seconds']
    
    # TP1: Early take-profit (within 30 minutes)
    if elapsed_seconds <= tp1_window and pnl_pct >= tp1_pct:
        return StrategyDecision(
            signal=Signal.SELL,
            symbol=pos.position_asset,
            size_base=None,  # Full position
            reason=f"TP1 hit: {pnl_pct*100:.3f}% in {elapsed_seconds/60:.1f}m"
        )
    
    # TP2: Later take-profit (after 30 minutes)
    if elapsed_seconds > tp1_window and pnl_pct >= tp2_pct:
        return StrategyDecision(
            signal=Signal.SELL,
            symbol=pos.position_asset,
            size_base=None,
            reason=f"TP2 hit: {pnl_pct*100:.3f}% at {elapsed_seconds/60:.1f}m"
        )
    
    # Time stop (60 minutes)
    if elapsed_seconds >= time_stop:
        return StrategyDecision(
            signal=Signal.SELL,
            symbol=pos.position_asset,
            size_base=None,
            reason=f"time stop: {elapsed_seconds/60:.1f}m, pnl={pnl_pct*100:.3f}%"
        )
    
    return StrategyDecision(
        signal=Signal.HOLD,
        symbol=pos.position_asset,
        size_base=None,
        reason=f"holding: {elapsed_seconds/60:.1f}m, pnl={pnl_pct*100:.3f}%"
    )
```

---

# PHASE 9: Main Loop

## Phase 9.1: Run Module

**File:** `src/run.py`

**Required Classes:**

```python
import signal
import time
from pathlib import Path

class TradingBot:
    """Main trading bot orchestrator."""
    
    def __init__(self,
                 config_dir: Path,
                 data_dir: Path,
                 dry_run: bool = False):
        """
        Initialize bot with all components.
        
        Args:
            config_dir: Path to config/ directory
            data_dir: Path to data/ directory
            dry_run: If True, use DryRunExecutor
        """
        self.running = True
        self._setup_signal_handlers()
        self._load_config(config_dir)
        self._initialize_components(data_dir, dry_run)
    
    def _setup_signal_handlers(self) -> None:
        """Register SIGINT/SIGTERM handlers for graceful shutdown."""
        signal.signal(signal.SIGINT, self._shutdown_handler)
        signal.signal(signal.SIGTERM, self._shutdown_handler)
    
    def _shutdown_handler(self, signum, frame) -> None:
        """Handle shutdown signal."""
        print(f"\nReceived signal {signum}, shutting down...")
        self.running = False
    
    def _load_config(self, config_dir: Path) -> None:
        """Load tokens.json and settings.json."""
    
    def _initialize_components(self, data_dir: Path, dry_run: bool) -> None:
        """Initialize all bot components."""
    
    def run(self) -> None:
        """
        Main trading loop.
        
        Loop order:
        1. Check if paused → clear if expired
        2. Update candles for all symbols
        3. Update RSI streams
        4. If in position: evaluate exit
        5. If flat: evaluate entry
        6. Save state
        7. NAV checkpoint (hourly)
        8. Sleep
        """
    
    def _cycle(self) -> None:
        """Single loop cycle."""
    
    def _update_candles_and_rsi(self) -> None:
        """Fetch prices and update RSI for all tradables."""
    
    def _handle_exit_check(self) -> None:
        """Check and execute exit if conditions met."""
    
    def _handle_entry_check(self) -> None:
        """Check and execute entry if conditions met."""
    
    def _execute_entry(self, decision) -> None:
        """Execute entry trade."""
    
    def _execute_exit(self, decision) -> None:
        """Execute exit trade and update counters."""
    
    def _nav_checkpoint(self) -> None:
        """Log NAV if checkpoint interval passed."""
    
    def _sleep_until_next_cycle(self) -> None:
        """Sleep for loop_sleep_seconds."""
```

**Main Loop Implementation:**

```python
def run(self) -> None:
    self.logger.log_event("STARTUP", details={"dry_run": self.dry_run})
    
    while self.running:
        try:
            self._cycle()
        except Exception as e:
            self.logger.log_error(
                context="run.cycle",
                attempt=None,
                error_code="CYCLE_ERROR",
                error_message=str(e)
            )
            time.sleep(5)  # Brief pause on error
    
    self.logger.log_event("SHUTDOWN")

def _cycle(self) -> None:
    # 1. Check pause status
    if self.risk_manager.is_paused():
        if self.risk_manager.clear_pause_if_expired():
            self.logger.log_event("PAUSE_END")
        else:
            self._sleep_until_next_cycle()
            return
    
    # 2-3. Update candles and RSI (only at candle boundaries)
    if self.candle_provider.is_new_candle(self._last_candle_processed):
        self._update_candles_and_rsi()
        self._last_candle_processed = self.candle_provider.mark_candle_processed()
    
    state = self.state_manager.load()
    
    # 4. Exit check (if in position) - MUST CHECK BEFORE ENTRY
    if state.position.in_position:
        self._handle_exit_check()
    
    # 5. Entry check (if flat)
    state = self.state_manager.load()  # Reload after potential exit
    if not state.position.in_position:
        self._handle_entry_check()
    
    # 6. Save state
    self.state_manager.save(state)
    
    # 7. NAV checkpoint
    self._nav_checkpoint()
    
    # 8. Sleep
    self._sleep_until_next_cycle()
```

---

## Phase 9.2: CLI Module

**File:** `src/cli.py`

**Required Functions:**

```python
import argparse
from pathlib import Path

def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Solana DEX RSI Mean Reversion Bot")
    
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=Path("config"),
        help="Path to configuration directory"
    )
    
    parser.add_argument(
        "--data-dir", 
        type=Path,
        default=Path("data"),
        help="Path to data directory"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in simulation mode without real transactions"
    )
    
    parser.add_argument(
        "--wallet",
        type=Path,
        help="Path to wallet keypair JSON file"
    )
    
    parser.add_argument(
        "--rpc-url",
        type=str,
        default="https://api.mainnet-beta.solana.com",
        help="Solana RPC endpoint URL"
    )
    
    return parser.parse_args()

def main():
    """Main entry point."""
    args = parse_args()
    
    # Validate paths
    if not args.config_dir.exists():
        print(f"Error: Config directory not found: {args.config_dir}")
        return 1
    
    args.data_dir.mkdir(parents=True, exist_ok=True)
    (args.data_dir / "logs").mkdir(exist_ok=True)
    
    # Initialize and run bot
    from .run import TradingBot
    
    bot = TradingBot(
        config_dir=args.config_dir,
        data_dir=args.data_dir,
        dry_run=args.dry_run
    )
    
    bot.run()
    return 0

if __name__ == "__main__":
    exit(main())
```

---

# PHASE 10: Deployment Scripts

## Phase 10.1: Run Script

**File:** `scripts/run.sh`

```bash
#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$BOT_DIR"

# Activate virtual environment if present
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Default arguments
CONFIG_DIR="${CONFIG_DIR:-$BOT_DIR/config}"
DATA_DIR="${DATA_DIR:-$BOT_DIR/data}"
DRY_RUN="${DRY_RUN:-false}"

# Build command
CMD="python -m src.cli --config-dir $CONFIG_DIR --data-dir $DATA_DIR"

if [ "$DRY_RUN" = "true" ]; then
    CMD="$CMD --dry-run"
fi

if [ -n "$WALLET_PATH" ]; then
    CMD="$CMD --wallet $WALLET_PATH"
fi

if [ -n "$RPC_URL" ]; then
    CMD="$CMD --rpc-url $RPC_URL"
fi

echo "Starting bot..."
echo "Config: $CONFIG_DIR"
echo "Data: $DATA_DIR"
echo "Dry run: $DRY_RUN"

exec $CMD
```

---

# BUILD SEQUENCE SUMMARY

## Recommended Implementation Order

### Stage 1: Foundation (Phases 1-2)
1. Phase 1.1: tokens.json configuration
2. Phase 1.2: settings.json configuration
3. Phase 2.1: utils.py
4. Phase 2.2: logger.py
5. Phase 2.3: state.py

### Stage 2: Network Layer (Phase 3)
6. Phase 3.1: wallet.py
7. Phase 3.2: dex.py

### Stage 3: Indicators (Phase 4)
8. Phase 4.1: candles.py
9. Phase 4.2: indicators_rsi.py

### Stage 4: Routing (Phase 5)
10. Phase 5.1: routes.py (RouteBuilder, RouteScorer)
11. Phase 5.2: routes.py (RouteCache)

### Stage 5: Execution (Phase 6)
12. Phase 6.1: execution.py (SwapExecutor)
13. Phase 6.2: execution.py (DryRunExecutor)

### Stage 6: Risk (Phase 7)
14. Phase 7.1: risk.py

### Stage 7: Strategy (Phase 8)
15. Phase 8.1: strategy_rsi_mr.py

### Stage 8: Integration (Phase 9)
16. Phase 9.1: run.py
17. Phase 9.2: cli.py

### Stage 9: Deployment (Phase 10)
18. Phase 10.1: run.sh

---

# VALIDATION CHECKLIST

## Per-Phase Validation

After each phase, verify:

- [ ] File exists at correct path
- [ ] All required functions/classes implemented
- [ ] Type hints on all function signatures
- [ ] Docstrings on all public functions
- [ ] No syntax errors (`python -m py_compile <file>`)
- [ ] Imports resolve correctly

## Integration Tests

After Stage 2 (Network Layer):
- [ ] Can load wallet from file
- [ ] Can fetch SOL balance
- [ ] Can get Jupiter quote

After Stage 4 (Routing):
- [ ] Route builder generates correct paths
- [ ] Route scorer gets quotes for all paths
- [ ] Best route selection logic works

After Stage 5 (Execution):
- [ ] DryRunExecutor completes without error
- [ ] Retry logic triggers on simulated failure

After Stage 7 (Strategy):
- [ ] RSI calculation matches expected values
- [ ] Entry conditions trigger correctly
- [ ] Exit conditions (TP1, TP2, time stop) work

After Stage 8 (Integration):
- [ ] Full loop runs in dry mode
- [ ] State persists across restarts
- [ ] Logs written to correct files
- [ ] Graceful shutdown works

---

# ERROR CODES REFERENCE

| Code | Context | Meaning |
|------|---------|---------|
| QUOTE_FAILED | dex.get_quote | Jupiter quote API error |
| SWAP_BUILD_FAILED | dex.build_swap | Transaction building error |
| TX_SEND_FAILED | wallet.send | Transaction submission error |
| TX_TIMEOUT | wallet.confirm | Confirmation timeout |
| RETRY | execution.swap | Retryable failure |
| EXHAUSTED | execution.swap | All retries failed |
| CYCLE_ERROR | run.cycle | Unexpected loop error |
| STATE_LOAD_ERROR | state.load | State file corruption |
| CONFIG_ERROR | cli.main | Configuration validation failure |
