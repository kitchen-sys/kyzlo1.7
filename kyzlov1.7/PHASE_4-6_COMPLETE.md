# Phase 4-6 Implementation Complete ✅

## Overview
Strategy factory pattern and dual-strategy implementations for time-based rotation.

**Completion Date:** $(Get-Date -Format "yyyy-MM-dd HH:mm")  
**Test Status:** ✅ All 11 tests passing  

---

## Phase 4: Strategy Factory Pattern

### Files Created
- **src/strategy_base.py** - Abstract base class for all strategies
- **src/strategy_factory.py** - Factory for dynamic strategy instantiation

### Features
- **StrategyDecision** dataclass with:
  - `action`: 'enter', 'exit', 'hold'
  - `size_pct`: Position size percentage
  - `is_forced_exit`: Flag for forced exits
  - `profit_target_usd`: USD-based profit target
  - `tp1_price` / `tp2_price`: Percentage-based targets
  - `time_stop_seconds`: Maximum hold time

- **BaseStrategy** ABC with:
  - `evaluate()`: Main decision logic (abstract)
  - `get_warmup_ticks()`: Required warmup period (abstract)
  - Helper methods: `_check_kill_switch()`, `_check_buys_disabled()`, `_in_position()`

- **StrategyFactory**:
  - `create_strategy(profile_config)`: Instantiates correct strategy
  - Supports: `'mean_reversion'` and `'rsi_scalp'` types
  - Dynamic imports to avoid circular dependencies

---

## Phase 5: ASIA_MR Mean Reversion Strategy

### File Created
- **src/strategy_mean_reversion.py** - Conservative overnight mean reversion

### Configuration (from settings.json)
```json
"ASIA_MR": {
  "active_window": "22:00-07:00",
  "strategy": {"type": "mean_reversion"},
  "entry": {
    "mr": {
      "lookback_ticks": 36,
      "min_deviation_bps": 45,
      "confirm_reversion_ticks": 2
    },
    "position_size": {"size_multiplier": 0.6},
    "max_plays_per_session": 3,
    "max_open_positions": 1,
    "warmup_ticks": 40
  },
  "exit": {
    "profit_targets_pct": [0.0015, 0.0022],
    "tp1_window_seconds": 2400,
    "time_stop_seconds": 4800
  }
}
```

### Entry Logic
1. **Rolling Mean Calculation**
   - Calculate average price over `lookback_ticks` (36 candles = ~18 hours)
   - Requires full history before evaluating

2. **Deviation Detection**
   - Calculate deviation: `abs(price - mean) / mean * 10000` (basis points)
   - Enter when deviation >= `min_deviation_bps` (45 bps = 0.45%)

3. **Reversion Confirmation**
   - Require `confirm_reversion_ticks` (2) consecutive prices moving back toward mean
   - Above mean: prices must be decreasing
   - Below mean: prices must be increasing

4. **Session Limits**
   - Max `max_plays_per_session` (3) entries per session
   - Respects `buys_disabled` flag (set after 2 forced losses)

5. **Position Sizing**
   - Base size: `1.0 / max_open_positions`
   - Applied multiplier: `size_multiplier` (0.6) = 60% of base

### Exit Logic
1. **TP1** (Quick Profit Target)
   - Target: `profit_targets_pct[0]` (0.15%)
   - Only within `tp1_window_seconds` (2400s = 40 min)

2. **TP2** (Main Target)
   - Target: `profit_targets_pct[1]` (0.22%)
   - No time limit

3. **Time Stop** (Forced Exit)
   - Trigger: `time_stop_seconds` (4800s = 80 min)
   - Marked as `is_forced_exit=True`

---

## Phase 6: USA_RSI Scalping Strategy

### File Created
- **src/strategy_rsi_scalp.py** - Fast-paced RSI scalping with USD targets

### Configuration (from settings.json)
```json
"USA_RSI": {
  "active_window": "07:00-22:00",
  "strategy": {"type": "rsi_scalp"},
  "entry": {
    "rsi": {
      "entry_rsi_low": 25,
      "consecutive_ticks": 2
    },
    "max_open_positions": 1,
    "warmup_ticks": 20
  },
  "exit": {
    "profit_target_usd": 0.35,
    "profit_window_seconds": 600,
    "hard_force_sell_seconds": 1080
  }
}
```

### Entry Logic
1. **RSI Threshold**
   - RSI < `entry_rsi_low` (25)

2. **Consecutive Confirmation**
   - Track `consecutive_ticks` (2) in `session.consecutive_low_rsi_candles`
   - Counter resets if RSI goes above threshold

3. **Session Checks**
   - Respects `buys_disabled` flag
   - Respects kill switch

### Exit Logic
1. **USD Profit Target**
   - Target: `profit_target_usd` ($0.35)
   - Only within `profit_window_seconds` (600s = 10 min)
   
2. **PnL Calculation**
   ```python
   qty = entry_value_usd / entry_price
   mark_value_usd = qty * current_price
   gross_pnl = mark_value_usd - entry_value_usd
   fee_usd = entry_value_usd * 0.006  # 0.6% total fees
   net_pnl = gross_pnl - fee_usd
   ```

3. **Hard Force Sell**
   - Trigger: `hard_force_sell_seconds` (1080s = 18 min)
   - Marked as `is_forced_exit=True`

---

## Testing Results

### Test Coverage (11 tests)
✅ Factory creates MeanReversionStrategy  
✅ Factory creates RSIScalpStrategy  
✅ MR strategy requires sufficient history  
✅ MR strategy detects deviation and reversion  
✅ MR strategy respects max plays limit  
✅ MR strategy forces exit at time stop  
✅ RSI scalp requires consecutive low RSI  
✅ RSI scalp calculates USD PnL correctly  
✅ RSI scalp exits at USD target  
✅ RSI scalp hard force sell works  
✅ Both strategies respect buys_disabled flag  

### Run Tests
```bash
python scripts/test_strategies.py
```

---

## Integration Points

### Main Loop Usage
```python
from scheduler import Scheduler
from strategy_factory import StrategyFactory
from state import StateManager

# Initialize
scheduler = Scheduler(settings['schedule'])
state_mgr = StateManager()

# Get active profile
active_profile_name = scheduler.get_active_profile(now_dt)
profile_config = settings['profiles'][active_profile_name]

# Create strategy
strategy = StrategyFactory.create_strategy(profile_config)

# Evaluate
decision = strategy.evaluate(
    symbol='SOL',
    rsi_result=rsi_data,
    price=current_price,
    state=state_mgr.get_state(),
    now_ts=time.time()
)

# Execute decision
if decision.action == 'enter':
    # Enter position
    # Store decision.tp1_price, decision.time_stop_seconds
elif decision.action == 'exit':
    # Exit position
    # Check decision.is_forced_exit for loss tracking
```

### State Requirements
Both strategies expect state dict with:
- `session`: Session state from SessionState dataclass
  - `current_profile`: Active profile name
  - `plays_taken`: Number of entries this session
  - `buys_disabled`: Bool flag
  - `consecutive_low_rsi_candles`: RSI counter (RSI scalp only)
  
- `position`: Position state from PositionState dataclass
  - `in_position`: Bool flag
  - `entry_time`: Timestamp of entry
  - `entry_price`: Entry price
  - `entry_value_usd`: USD value at entry (RSI scalp only)
  
- `kill_switch`: Bool or dict with 'active' key

---

## Next Steps (Phase 7-10)

### Phase 7: Forced Exit Tracking
- Implement forced loss counter
- Disable buys after 2 forced losses
- Reset on profile switch

### Phase 8: Main Loop Integration
- Combine scheduler, strategy factory, execution
- Profile switching logic
- Session reset on switch

### Phase 9: End-to-End Testing
- Test profile switches at 07:00 and 22:00
- Test forced loss tracking
- Test USD vs percentage exits

### Phase 10: Documentation & Live Launch
- System overview
- Monitoring guide
- Emergency procedures

---

## Key Design Decisions

1. **Factory Pattern**
   - Enables dynamic strategy switching
   - Clean separation of concerns
   - Easy to add new strategies

2. **Unified Interface**
   - Both strategies share `evaluate()` signature
   - Main loop doesn't care which strategy is active
   - Session state tracking in base class

3. **USD vs Percentage Targets**
   - ASIA_MR: Percentage-based (0.15%, 0.22%)
   - USA_RSI: USD-based ($0.35)
   - Different exit logic but same forced exit pattern

4. **Conservative Sizing**
   - ASIA_MR: 60% of base size (overnight safety)
   - USA_RSI: 100% of base size (daytime liquidity)

5. **Time-Based Exits**
   - ASIA_MR: 80-minute time stop (avoid gap risk)
   - USA_RSI: 18-minute hard force (tight scalping)

---

**Status:** Ready for Phase 7 (Forced Exit Tracking)
