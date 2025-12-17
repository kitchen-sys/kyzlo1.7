# Agent Build Rules - Solana DEX RSI Bot

## CRITICAL: Read This First

You are building a Solana DEX trading bot. Follow these rules EXACTLY. Do not skip steps. Do not improvise.

**Your skill level:** You are a capable but not genius-level agent. When in doubt, follow the rules literally.

**Reference document:** `/home/claude/bot/docs/BUILD_PLAN.md` contains all specifications. READ IT before each phase.

---

## RULE 1: File Locations (Memorize These)

```
/home/claude/bot/
├── config/
│   ├── tokens.json      ← Token definitions
│   └── settings.json    ← Bot settings
├── src/
│   ├── __init__.py      ← Empty file (required)
│   ├── utils.py         ← Helper functions
│   ├── logger.py        ← Logging system
│   ├── state.py         ← State management
│   ├── wallet.py        ← Solana wallet
│   ├── dex.py           ← Jupiter API
│   ├── candles.py       ← Price data
│   ├── indicators_rsi.py ← RSI calculator
│   ├── routes.py        ← Path routing
│   ├── execution.py     ← Swap execution
│   ├── risk.py          ← Risk checks
│   ├── strategy_rsi_mr.py ← Trading strategy
│   ├── run.py           ← Main loop
│   └── cli.py           ← Command line
├── data/
│   ├── state.json       ← Persistent state
│   └── logs/            ← Log files
└── scripts/
    └── run.sh           ← Start script
```

---

## RULE 2: Build Order (Do NOT Skip Ahead)

Build files in this EXACT order. Complete each file before moving to the next.

### Stage 1: Config
1. `config/tokens.json`
2. `config/settings.json`

### Stage 2: Utilities
3. `src/utils.py`
4. `src/logger.py`
5. `src/state.py`

### Stage 3: Network
6. `src/wallet.py`
7. `src/dex.py`

### Stage 4: Indicators
8. `src/candles.py`
9. `src/indicators_rsi.py`

### Stage 5: Routing
10. `src/routes.py`

### Stage 6: Execution
11. `src/execution.py`

### Stage 7: Risk
12. `src/risk.py`

### Stage 8: Strategy
13. `src/strategy_rsi_mr.py`

### Stage 9: Integration
14. `src/run.py`
15. `src/cli.py`

### Stage 10: Scripts
16. `scripts/run.sh`

---

## RULE 3: Before Writing Any File

Do these checks EVERY TIME before creating or editing a file:

### Step A: Read the spec
```
Open BUILD_PLAN.md and find the section for this file.
Read the ENTIRE section before writing code.
```

### Step B: Check dependencies
```
Look at the imports needed.
Verify those files exist and are complete.
If a dependency is missing, STOP and build it first.
```

### Step C: Understand inputs and outputs
```
What does this file receive?
What does this file return?
Write these down before coding.
```

---

## RULE 4: How to Write Each File

Follow this template for EVERY file:

### Step 1: Write the imports section
```python
# Standard library imports first
import json
import time
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

# Third party imports second
import httpx

# Local imports last
from .utils import now_ts, safe_get
```

### Step 2: Write constants/config
```python
# Constants at top of file
DEFAULT_TIMEOUT = 30
API_BASE = "https://api.example.com"
```

### Step 3: Write dataclasses/types
```python
@dataclass
class MyResult:
    value: float
    status: str
```

### Step 4: Write the main class
```python
class MyClass:
    def __init__(self, param1, param2):
        self.param1 = param1
        self.param2 = param2
    
    def main_method(self):
        pass
```

### Step 5: Add docstrings to ALL public methods
```python
def my_function(x: int) -> str:
    """
    One line description.
    
    Args:
        x: What x is
        
    Returns:
        What it returns
    """
    pass
```

---

## RULE 5: Validation After Each File

Run these commands after creating each Python file:

### Check 1: Syntax is valid
```bash
python3 -m py_compile src/YOUR_FILE.py
```
If this fails: FIX THE SYNTAX ERROR before continuing.

### Check 2: Imports work
```bash
cd /home/claude/bot && python3 -c "from src.YOUR_MODULE import *"
```
If this fails: Check that dependency files exist.

### Check 3: No obvious errors
```bash
python3 -c "
from src.YOUR_MODULE import YourClass
obj = YourClass(test_params)
print('OK')
"
```

---

## RULE 6: Common Patterns (Copy These)

### Pattern A: Safe dictionary access
```python
def safe_get(d: dict, key: str, default=None):
    """Get dict value safely."""
    if d is None:
        return default
    return d.get(key, default)
```

### Pattern B: Atomic file write
```python
def save_json(path: Path, data: dict) -> None:
    """Write JSON atomically."""
    temp = path.with_suffix('.tmp')
    with open(temp, 'w') as f:
        json.dump(data, f, indent=2)
    temp.rename(path)  # Atomic on POSIX
```

### Pattern C: Retry with backoff
```python
def retry_with_backoff(fn, max_attempts=3, backoff=[1,2,4]):
    """Retry function with exponential backoff."""
    last_error = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as e:
            last_error = e
            if attempt < max_attempts - 1:
                time.sleep(backoff[attempt])
    raise last_error
```

### Pattern D: HTTP request with error handling
```python
def fetch_json(url: str, timeout: int = 30) -> dict:
    """Fetch JSON from URL."""
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        raise RuntimeError(f"HTTP error: {e}")
```

### Pattern E: JSONL logging
```python
def log_jsonl(path: Path, data: dict) -> None:
    """Append JSON line to file."""
    with open(path, 'a') as f:
        f.write(json.dumps(data) + '\n')
```

---

## RULE 7: Token Configuration (Exact Values)

Use these EXACT mint addresses in `tokens.json`:

```json
{
  "tokens": ["USDC", "USDT", "SOL", "JUP", "BONK", "WIF", "JTO", "PYTH"],
  "mints": {
    "USDC": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "USDT": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
    "SOL": "So11111111111111111111111111111111111111112",
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "PYTH": "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3"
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

---

## RULE 8: API Endpoints (Exact URLs)

### Jupiter Quote API
```
GET https://quote-api.jup.ag/v6/quote
Query params:
  - inputMint: string (mint address)
  - outputMint: string (mint address)
  - amount: string (raw amount as string)
  - slippageBps: int (e.g., 30)
```

### Jupiter Swap API
```
POST https://quote-api.jup.ag/v6/swap
Body (JSON):
{
  "quoteResponse": <quote object from above>,
  "userPublicKey": "<wallet pubkey>",
  "wrapAndUnwrapSol": true,
  "dynamicComputeUnitLimit": true,
  "prioritizationFeeLamports": "auto"
}
```

### Jupiter Price API
```
GET https://api.jup.ag/price/v2
Query params:
  - ids: comma-separated mint addresses
```

### Solana RPC
```
POST https://api.mainnet-beta.solana.com
Body (JSON-RPC):
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "<method_name>",
  "params": [...]
}
```

---

## RULE 9: Error Handling (Always Do This)

### Every API call needs try/except
```python
try:
    result = call_api()
except Exception as e:
    self.logger.log_error(
        context="where_it_happened",
        attempt=attempt_number,
        error_code="ERROR_TYPE",
        error_message=str(e)
    )
    raise
```

### Every file operation needs try/except
```python
try:
    with open(path, 'r') as f:
        data = json.load(f)
except FileNotFoundError:
    data = default_value
except json.JSONDecodeError as e:
    raise RuntimeError(f"Invalid JSON in {path}: {e}")
```

---

## RULE 10: Testing Commands (Run After Each Stage)

### After Stage 1 (Config):
```bash
cd /home/claude/bot
python3 -c "
import json
with open('config/tokens.json') as f:
    tokens = json.load(f)
print('Tokens:', tokens['tokens'])
print('OK')
"
```

### After Stage 2 (Utilities):
```bash
cd /home/claude/bot
python3 -c "
from src.utils import now_ts, bps_to_pct, to_raw
print('Timestamp:', now_ts())
print('15 bps =', bps_to_pct(15))
print('1.5 USDC raw =', to_raw(1.5, 6))
print('OK')
"
```

### After Stage 3 (Network):
```bash
cd /home/claude/bot
python3 -c "
from src.dex import JupiterClient
client = JupiterClient('test_pubkey')
print('JupiterClient initialized')
print('OK')
"
```

### After Stage 4 (Indicators):
```bash
cd /home/claude/bot
python3 -c "
from src.indicators_rsi import RSICalculator
calc = RSICalculator(period=21, warmup_ticks=63)
# Feed some test prices
prices = [100 + i*0.1 for i in range(25)]
for p in prices:
    result = calc.update(p)
print('Tick count:', result.tick_count)
print('Initialized:', result.initialized)
print('RSI:', result.value)
print('OK')
"
```

### After Full Build:
```bash
cd /home/claude/bot
python3 -c "
from src.run import TradingBot
from pathlib import Path
# Just test initialization
print('All imports work')
print('OK')
"
```

---

## RULE 11: If Something Breaks

### Problem: Import error
```
Solution:
1. Check the file exists
2. Check __init__.py exists in src/
3. Check the import path matches the file location
4. Check the function/class name is spelled correctly
```

### Problem: Syntax error
```
Solution:
1. Run: python3 -m py_compile src/FILE.py
2. Look at the line number in the error
3. Common issues:
   - Missing colon after def/class/if/for
   - Mismatched parentheses/brackets
   - Wrong indentation
   - Missing commas in lists/dicts
```

### Problem: API returns error
```
Solution:
1. Print the full response: print(resp.text)
2. Check the URL is exactly correct
3. Check the parameters match the API spec
4. Check you're using the right HTTP method (GET vs POST)
```

### Problem: "None has no attribute X"
```
Solution:
1. Add None checks before accessing:
   if obj is not None:
       obj.method()
2. Use safe_get() for dictionaries
3. Use default values: value = x or default
```

---

## RULE 12: Code Quality Checklist

Before marking ANY file complete, verify:

- [ ] All functions have type hints
- [ ] All public functions have docstrings
- [ ] No bare `except:` statements (always specify exception type)
- [ ] No hardcoded values (use config)
- [ ] No print() statements (use logger)
- [ ] All file paths use Path objects
- [ ] All API calls have timeout parameter
- [ ] All loops have exit conditions

---

## RULE 13: Exact Function Signatures

Copy these EXACTLY when implementing:

### utils.py
```python
def now_ts() -> float: ...
def now_iso() -> str: ...
def candle_boundary(ts: float, timeframe_seconds: int) -> float: ...
def bps_to_pct(bps: float) -> float: ...
def pct_to_bps(pct: float) -> float: ...
def to_raw(amount: float, decimals: int) -> int: ...
def from_raw(raw: int, decimals: int) -> float: ...
def safe_get(d: dict, key: str, default=None): ...
def safe_float(val, default: float = 0.0) -> float: ...
```

### logger.py
```python
class BotLogger:
    def __init__(self, log_dir: Path): ...
    def log_quote(self, pair: str, path: list, hops: int, 
                  expected_out: float, min_out: float, 
                  slippage_bps: float, price_impact_bps: float = None) -> None: ...
    def log_trade(self, action: str, base_stable: str, asset: str,
                  entry_time: float, exit_time: float, entry_cost_base: float,
                  exit_base_out: float, pnl_pct: float, path_used: list,
                  attempts: int, tx_signature: str, status: str) -> None: ...
    def log_event(self, event_type: str, nav_base: float = None,
                  reason: str = None, details: dict = None) -> None: ...
    def log_error(self, context: str, attempt: int, error_code: str,
                  error_message: str, tx_signature: str = None) -> None: ...
```

### state.py
```python
@dataclass
class RSIStreamState:
    symbol: str
    last_close: Optional[float] = None
    avg_gain: float = 0.0
    avg_loss: float = 0.0
    tick_count: int = 0
    initialized: bool = False
    last_rsi: Optional[float] = None

@dataclass
class PositionState:
    in_position: bool = False
    position_asset: Optional[str] = None
    entry_time: Optional[float] = None
    entry_cost_base: float = 0.0
    position_qty: float = 0.0
    entry_tx: Optional[str] = None

@dataclass
class CounterState:
    consecutive_losses: int = 0
    consecutive_failures: int = 0
    daily_trade_count: int = 0
    daily_pnl_base: float = 0.0
    last_nav_base: float = 0.0

@dataclass
class KillSwitchState:
    active: bool = False
    reason: Optional[str] = None
    paused_until: Optional[float] = None

@dataclass
class BotState:
    base_stable: str = "USDC"
    global_tick_count: int = 0
    rsi_streams: dict = field(default_factory=dict)
    position: PositionState = field(default_factory=PositionState)
    counters: CounterState = field(default_factory=CounterState)
    kill_switch: KillSwitchState = field(default_factory=KillSwitchState)

class StateManager:
    def __init__(self, state_path: Path): ...
    def load(self) -> BotState: ...
    def save(self, state: BotState) -> None: ...
```

### dex.py
```python
@dataclass
class Quote:
    input_mint: str
    output_mint: str
    in_amount: int
    out_amount: int
    other_amount_threshold: int
    slippage_bps: int
    price_impact_pct: Optional[float]
    route_plan: list
    context_slot: int
    raw_response: dict

class JupiterClient:
    def __init__(self, wallet_pubkey: str): ...
    def get_quote(self, input_mint: str, output_mint: str, 
                  amount: int, slippage_bps: int = 30) -> Quote: ...
    def build_swap_transaction(self, quote: Quote) -> bytes: ...
    def get_price(self, symbol: str, vs_symbol: str = "USDC",
                  mints: dict = None) -> float: ...
```

### indicators_rsi.py
```python
@dataclass
class RSIResult:
    value: Optional[float]
    tick_count: int
    initialized: bool
    is_ready: bool

class RSICalculator:
    def __init__(self, period: int = 21, warmup_ticks: int = 63): ...
    def update(self, close: float) -> RSIResult: ...
    def get_rsi(self) -> Optional[float]: ...
    def is_ready(self) -> bool: ...
    def load_state(self, state: dict) -> None: ...
    def save_state(self) -> dict: ...

class MultiAssetRSI:
    def __init__(self, symbols: list, period: int = 21, warmup_ticks: int = 63): ...
    def update_all(self, prices: dict) -> dict: ...
    def get_eligible_entries(self, threshold: float = 28.0) -> list: ...
```

### execution.py
```python
class ExecutionStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"

@dataclass
class ExecutionResult:
    status: ExecutionStatus
    tx_signature: Optional[str]
    attempts: int
    final_out_amount: Optional[int]
    error_message: Optional[str]

class SwapExecutor:
    def __init__(self, wallet, dex_client, logger, 
                 max_attempts: int = 4, backoff_seconds: list = None,
                 timeout_seconds: int = 30): ...
    def execute_swap(self, input_mint: str, output_mint: str,
                     amount: int, slippage_bps: int) -> ExecutionResult: ...
```

### risk.py
```python
class RiskCheckResult(Enum):
    PASS = "pass"
    REJECT_SLIPPAGE = "reject_slippage"
    REJECT_PAUSED = "reject_paused"
    # ... etc

@dataclass
class RiskDecision:
    allowed: bool
    reason: RiskCheckResult
    details: Optional[str] = None

class RiskManager:
    def __init__(self, settings: dict, token_config: dict, 
                 state_manager, logger): ...
    def check_can_open_position(self) -> RiskDecision: ...
    def record_trade_result(self, pnl_base: float, pnl_pct: float) -> None: ...
    def record_execution_failure(self) -> None: ...
    def check_kill_switch_triggers(self) -> bool: ...
    def is_paused(self) -> bool: ...
    def get_max_slippage_for_symbol(self, symbol: str) -> int: ...
    def get_min_edge_for_symbol(self, symbol: str) -> int: ...
```

### strategy_rsi_mr.py
```python
class Signal(Enum):
    HOLD = "hold"
    BUY = "buy"
    SELL = "sell"

@dataclass
class StrategyDecision:
    signal: Signal
    symbol: Optional[str]
    size_base: Optional[float]
    reason: str
    expected_edge_bps: Optional[float] = None

class RSIMeanReversionStrategy:
    def __init__(self, settings: dict, token_config: dict,
                 rsi_manager, dex_client, risk_manager,
                 state_manager, logger): ...
    def evaluate(self) -> StrategyDecision: ...
```

### run.py
```python
class TradingBot:
    def __init__(self, config_dir: Path, data_dir: Path, 
                 dry_run: bool = False): ...
    def run(self) -> None: ...
```

---

## RULE 14: RSI Calculation (Copy Exactly)

```python
def update(self, close: float) -> RSIResult:
    self.tick_count += 1
    
    # First close: just store it
    if self.last_close is None:
        self.last_close = close
        return RSIResult(value=None, tick_count=self.tick_count,
                        initialized=False, is_ready=False)
    
    # Calculate delta
    delta = close - self.last_close
    gain = max(delta, 0)
    loss = max(-delta, 0)
    self.last_close = close
    
    # Initialization phase: collect first N deltas
    if not self.initialized:
        self._init_gains.append(gain)
        self._init_losses.append(loss)
        
        # Initialize after period deltas
        if len(self._init_gains) >= self.period:
            self.avg_gain = sum(self._init_gains[:self.period]) / self.period
            self.avg_loss = sum(self._init_losses[:self.period]) / self.period
            self.initialized = True
            self._init_gains = []
            self._init_losses = []
    else:
        # Wilder smoothing
        self.avg_gain = (self.avg_gain * (self.period - 1) + gain) / self.period
        self.avg_loss = (self.avg_loss * (self.period - 1) + loss) / self.period
    
    # Calculate RSI
    rsi_value = None
    if self.initialized:
        if self.avg_loss == 0:
            rsi_value = 100.0 if self.avg_gain > 0 else 50.0
        else:
            rs = self.avg_gain / self.avg_loss
            rsi_value = 100.0 - (100.0 / (1.0 + rs))
    
    return RSIResult(
        value=rsi_value,
        tick_count=self.tick_count,
        initialized=self.initialized,
        is_ready=self.tick_count >= self.warmup_ticks
    )
```

---

## RULE 15: Main Loop Order (Never Change This)

```python
def _cycle(self):
    # 1. Check pause - ALWAYS FIRST
    if self.risk_manager.is_paused():
        if self.risk_manager.clear_pause_if_expired():
            self.logger.log_event("PAUSE_END")
        else:
            return  # Skip this cycle
    
    # 2. Update candles (only at candle boundaries)
    if self.candle_provider.is_new_candle(self._last_candle):
        self._update_candles_and_rsi()
        self._last_candle = self.candle_provider.mark_candle_processed()
    
    # 3. Load current state
    state = self.state_manager.load()
    
    # 4. EXIT CHECK - MUST BE BEFORE ENTRY
    if state.position.in_position:
        self._handle_exit_check()
        state = self.state_manager.load()  # Reload after potential exit
    
    # 5. ENTRY CHECK - ONLY IF FLAT
    if not state.position.in_position:
        self._handle_entry_check()
    
    # 6. Save state
    self.state_manager.save(state)
    
    # 7. NAV checkpoint (hourly)
    self._nav_checkpoint()
    
    # 8. Sleep
    time.sleep(self.settings['timing']['loop_sleep_seconds'])
```

---

## RULE 16: Dependencies (Install These)

```bash
pip install httpx solders base58
```

Required packages:
- `httpx` - HTTP client for API calls
- `solders` - Solana transaction handling
- `base58` - Address encoding

Standard library (no install needed):
- `json`, `time`, `pathlib`, `dataclasses`, `typing`, `enum`, `signal`

---

## RULE 17: Final Checklist

Before declaring the build complete:

### Config Files
- [ ] tokens.json exists with all 8 tokens
- [ ] settings.json exists with all required fields
- [ ] All mint addresses are valid (base58, 32-44 chars)

### Source Files
- [ ] All 14 .py files exist in src/
- [ ] __init__.py exists (can be empty)
- [ ] All files pass syntax check
- [ ] All imports resolve

### Data Files
- [ ] data/ directory exists
- [ ] data/logs/ directory exists
- [ ] state.json can be created/loaded

### Integration
- [ ] Can import TradingBot without error
- [ ] Can run in dry mode for 1 cycle
- [ ] Logs are written correctly
- [ ] State persists after restart

---

## RULE 18: Asking for Help

If you are stuck, provide:

1. **Exact error message** (copy/paste)
2. **File and line number** where error occurs
3. **What you were trying to do**
4. **What you already tried**

Format:
```
ERROR: [paste error here]
FILE: src/whatever.py line 45
TRYING TO: [what you wanted to happen]
TRIED: [what you already attempted]
```

---

## QUICK REFERENCE CARD

### File Creation Order
```
1. config/tokens.json
2. config/settings.json
3. src/utils.py
4. src/logger.py
5. src/state.py
6. src/wallet.py
7. src/dex.py
8. src/candles.py
9. src/indicators_rsi.py
10. src/routes.py
11. src/execution.py
12. src/risk.py
13. src/strategy_rsi_mr.py
14. src/run.py
15. src/cli.py
16. scripts/run.sh
```

### Key Numbers
```
RSI Period: 21
Warmup Ticks: 63 (3 × 21)
Entry RSI: ≤ 28
TP1: +0.20% within 30 min
TP2: +0.30% after 30 min
Time Stop: 60 min
Max Retries: 4
Backoff: [1, 2, 4, 8] seconds
Pause Duration: 3600 seconds (1 hour)
```

### Tier Slippage
```
Tier A (SOL, JUP, JTO, PYTH): 30 bps max, 8 bps min edge
Tier B (BONK, WIF): 50 bps max, 15 bps min edge
```

### API URLs
```
Quote: https://quote-api.jup.ag/v6/quote
Swap:  https://quote-api.jup.ag/v6/swap
Price: https://api.jup.ag/price/v2
RPC:   https://api.mainnet-beta.solana.com
```
