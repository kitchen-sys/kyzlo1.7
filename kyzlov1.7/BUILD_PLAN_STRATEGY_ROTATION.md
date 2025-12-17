# Phased Build Plan: Scheduled Strategy Rotation
**Target:** Implement ASIA_MR ↔ USA_RSI time-based strategy switching  
**Date:** December 17, 2025

---

## Overview

This build adds **time-of-day strategy rotation** with two distinct profiles:
- **ASIA_MR** (22:00-07:00 NY): Conservative overnight mean reversion
- **USA_RSI** (07:00-22:00 NY): Aggressive RSI scalping with USD profit targets

**Complexity:** Medium-High  
**Estimated Total Time:** 12-20 hours  
**Dependencies:** Requires timezone handling (zoneinfo), PnL calculation enhancements

---

## Phase 1: Foundation - Schedule & Profile Infrastructure
**Goal:** Add config schema for schedule/profiles without changing runtime behavior  
**Time Estimate:** 2-3 hours  
**Risk Level:** Low

### 1.1 Configuration Schema
**Files to modify:**
- `config/settings.json`
- `src/config_loader.py` (new file)

**Tasks:**
- [ ] Create new `settings.json` with `schedule` and `profiles` sections
- [ ] Move existing `indicator`, `entry`, `exit`, `risk` into `profiles.USA_RSI`
- [ ] Add `profiles.ASIA_MR` with conservative parameters
- [ ] Keep `bot_identity`, `timing`, `routing`, `execution` at top level
- [ ] Create `config_loader.py` module for schema validation

**Validation:**
```python
# Must validate:
- schedule.timezone is valid (e.g., "America/New_York")
- schedule.switches has no overlaps
- All referenced profiles exist in profiles dict
- Time formats are HH:MM (24-hour)
- Profiles contain all required fields
```

**Deliverables:**
- Updated `settings.json` with both profiles
- `config_loader.py` with validation functions
- Unit test: `test_config_validation.py`

**Acceptance Criteria:**
- Bot loads config without errors
- Validation catches missing/invalid profiles
- Validation catches overlapping time windows

---

## Phase 2: Time-Based Profile Selection
**Goal:** Implement timezone-aware schedule logic to select active profile  
**Time Estimate:** 2-3 hours  
**Risk Level:** Medium (timezone edge cases)

### 2.1 Schedule Manager
**Files to create:**
- `src/scheduler.py`

**Tasks:**
- [ ] Create `Scheduler` class with timezone support (zoneinfo)
- [ ] Implement `get_active_profile(current_time) -> str`
- [ ] Handle midnight-crossing windows (22:00 → 07:00)
- [ ] Add helper: `get_next_switch_time(current_time) -> datetime`
- [ ] Log profile switches

**Edge Cases to Handle:**
```python
# Window crossing midnight
{ "from": "22:00", "to": "07:00", "profile": "ASIA_MR" }
# Check: time >= 22:00 OR time < 07:00

# DST transitions (America/New_York)
# Must use timezone-aware datetime, not naive
```

**Deliverables:**
- `scheduler.py` with full timezone handling
- Unit test: `test_scheduler.py` covering:
  - Same-day windows (07:00-22:00)
  - Midnight-crossing windows (22:00-07:00)
  - DST transitions (March/November)
  - Next switch calculation

**Acceptance Criteria:**
- Correctly identifies ASIA_MR from 22:00-07:00 NY time
- Correctly identifies USA_RSI from 07:00-22:00 NY time
- Handles DST changes without errors
- Logs profile changes

---

## Phase 3: Session State Management
**Goal:** Add profile-specific session counters that reset on profile change  
**Time Estimate:** 2-4 hours  
**Risk Level:** Medium

### 3.1 Session State Extension
**Files to modify:**
- `src/state.py`

**Tasks:**
- [ ] Add `SessionState` dataclass with:
  - `current_profile: str`
  - `session_start_ts: float`
  - `forced_loss_count: int`
  - `buys_disabled: bool`
  - `plays_taken: int` (entries opened this session)
  - `forced_exits_this_session: int`
- [ ] Add `SessionState` to `BotState`
- [ ] Implement session reset logic when profile changes
- [ ] Add session metrics to state.json persistence

**Session Reset Trigger:**
```python
# In main loop:
new_profile = scheduler.get_active_profile(now)
if new_profile != state.session.current_profile:
    state.session.reset(new_profile, now)
    logger.log_event('PROFILE_SWITCH', details={
        'from': state.session.current_profile,
        'to': new_profile
    })
```

**Deliverables:**
- Updated `state.py` with SessionState
- Session reset logic
- Unit test: `test_session_state.py`

**Acceptance Criteria:**
- Session state persists across bot restarts
- Counters reset to 0 when profile switches
- `buys_disabled` flag resets on profile change

---

## Phase 4: Strategy Type Abstraction
**Goal:** Support multiple strategy types (mean_reversion, rsi_scalp) via factory pattern  
**Time Estimate:** 3-4 hours  
**Risk Level:** Medium-High

### 4.1 Strategy Factory
**Files to create:**
- `src/strategy_factory.py`

**Files to modify:**
- `src/strategy_rsi_mr.py` (rename to `strategy_rsi_scalp.py`)
- `src/strategy_mean_reversion.py` (new)

**Tasks:**
- [ ] Create `StrategyFactory` class
- [ ] Implement factory method: `create_strategy(profile_config) -> BaseStrategy`
- [ ] Define `BaseStrategy` interface (abstract base class)
- [ ] Refactor existing RSI strategy as `RSIScalpStrategy`
- [ ] Create new `MeanReversionStrategy` for ASIA profile
- [ ] Both strategies return `StrategyDecision` (keep interface)

**Strategy Interface:**
```python
class BaseStrategy(ABC):
    @abstractmethod
    def evaluate(self, symbol, rsi_result, price, state, now_ts) -> StrategyDecision:
        pass
    
    @abstractmethod
    def get_warmup_ticks(self) -> int:
        pass
```

**Deliverables:**
- `strategy_factory.py`
- `strategy_mean_reversion.py` (ASIA_MR logic)
- Refactored `strategy_rsi_scalp.py` (USA_RSI logic)
- Unit tests for both strategies

**Acceptance Criteria:**
- Factory creates correct strategy based on profile.strategy.type
- Both strategies implement same interface
- Existing RSI behavior unchanged (backward compatible)

---

## Phase 5: Mean Reversion Strategy (ASIA_MR)
**Goal:** Implement conservative overnight mean reversion logic  
**Time Estimate:** 3-5 hours  
**Risk Level:** High (new strategy logic)

### 5.1 ASIA_MR Entry Logic
**Implementation in:** `src/strategy_mean_reversion.py`

**Requirements:**
- [ ] Calculate price deviation from lookback average
- [ ] Entry when deviation >= `min_deviation_bps` (default: 45 bps)
- [ ] Confirm reversion: price moves back toward mean for N ticks
- [ ] Conservative sizing: `size_multiplier * base_size` (0.6x)
- [ ] Respect `max_plays_per_session` (default: 3)
- [ ] Check `buys_disabled` flag before entry

**Entry Logic:**
```python
# Compute rolling average over lookback_ticks
mean_price = average(recent_closes[-lookback_ticks:])
deviation_bps = abs(price - mean_price) / mean_price * 10000

# Entry conditions:
if deviation_bps >= min_deviation_bps:
    if price_moving_toward_mean(confirm_ticks):
        if session.plays_taken < max_plays_per_session:
            if not session.buys_disabled:
                return enter()
```

### 5.2 ASIA_MR Exit Logic
**Requirements:**
- [ ] TP1: +0.15% profit within 40 min (2400s)
- [ ] TP2: +0.22% profit anytime
- [ ] Time stop: 80 min (4800s) - **forced exit**
- [ ] Track forced exits for loss counter

**Forced Exit Detection:**
```python
# In exit logic:
if age_seconds >= time_stop_seconds:
    decision = StrategyDecision(action='exit', reason='time_stop_forced')
    decision.is_forced_exit = True  # FLAG for session counting
    return decision
```

**Deliverables:**
- Complete `MeanReversionStrategy` class
- Unit tests: entry conditions, exit conditions
- Integration test with session state

**Acceptance Criteria:**
- Enters on mean reversion with confirmation
- Respects max plays limit (3)
- Longer patience windows than USA
- Flags forced exits correctly

---

## Phase 6: RSI Scalp Strategy (USA_RSI)
**Goal:** Implement aggressive daytime RSI scalping with USD targets  
**Time Estimate:** 3-5 hours  
**Risk Level:** High (USD PnL calculation)

### 6.1 USA_RSI Entry Logic
**Implementation in:** `src/strategy_rsi_scalp.py`

**Requirements:**
- [ ] RSI period: 14 (not 21)
- [ ] Entry: RSI < 25 **for 2 consecutive candles**
- [ ] Implement consecutive candle tracking in state
- [ ] Standard position sizing (no multiplier)

**Entry Logic:**
```python
# Track RSI history in session state
if rsi_result.rsi < entry_rsi:
    session.consecutive_low_rsi_candles += 1
else:
    session.consecutive_low_rsi_candles = 0

# Entry when confirmation met
if session.consecutive_low_rsi_candles >= confirm_consecutive_ticks:
    return enter()
```

### 6.2 USD Profit Target Exit
**New Feature:** Exit based on absolute USD profit, not percentage

**Requirements:**
- [ ] Calculate position value in USD at entry
- [ ] Track mark-to-market USD value on each tick
- [ ] Compute gross PnL in USD
- [ ] Estimate fees (simple model: fee_bps * trade_value)
- [ ] Exit when `net_pnl_usd >= profit_target_usd`

**PnL Calculation:**
```python
# At entry:
entry_value_usd = position_qty * entry_price  # in base stable
fees_entry = entry_value_usd * (execution.max_slippage_bps / 10000)

# On each tick:
mark_value_usd = position_qty * current_price
fees_exit_estimate = mark_value_usd * (execution.max_slippage_bps / 10000)
gross_pnl = mark_value_usd - entry_value_usd
net_pnl_usd = gross_pnl - (fees_entry + fees_exit_estimate)

# Exit conditions:
if net_pnl_usd >= profit_target_usd and age_seconds <= profit_window_seconds:
    return exit('take_profit')
elif age_seconds >= hard_force_sell_seconds:
    return exit('forced_time_stop')
```

**Files to modify:**
- `src/state.py` - add PnL tracking to PositionState
- `src/strategy_rsi_scalp.py` - implement USD exit logic

**Deliverables:**
- USD-based PnL calculator
- RSI scalp strategy with consecutive candle logic
- Unit tests for PnL math
- Integration test: $0.35 target within 10 min

**Acceptance Criteria:**
- Enters only after RSI < 25 for 2 candles
- Exits at $0.35 profit (if within 10 min)
- Forces sell at 18 minutes (1080s)
- Correctly computes USD PnL with fees

---

## Phase 7: Forced Exit Tracking & Buy Disable
**Goal:** Implement ASIA_MR safety: disable buys after 2 forced-loss exits  
**Time Estimate:** 2-3 hours  
**Risk Level:** Medium

### 7.1 Forced Exit Detection
**Files to modify:**
- `src/run.py` (main loop)
- `src/strategy_mean_reversion.py`

**Tasks:**
- [ ] Add `is_forced_exit: bool` flag to StrategyDecision
- [ ] Detect forced exits (time_stop or force_sell timer)
- [ ] Compute realized PnL in USD on exit
- [ ] If forced AND PnL < 0: increment `forced_loss_count`
- [ ] If `forced_loss_count >= 2`: set `buys_disabled = True`

**Implementation:**
```python
# In main loop after exit:
if decision.is_forced_exit:
    realized_pnl_usd = calculate_realized_pnl(entry, exit_fill)
    
    if realized_pnl_usd < 0:
        state.session.forced_loss_count += 1
        logger.log_event('FORCED_LOSS', details={
            'count': state.session.forced_loss_count,
            'pnl_usd': realized_pnl_usd
        })
        
        if state.session.forced_loss_count >= 2:
            state.session.buys_disabled = True
            logger.log_event('BUYS_DISABLED', reason='two_forced_losses')
```

### 7.2 Buy Gate Check
**Tasks:**
- [ ] Check `session.buys_disabled` before any entry
- [ ] Log rejected entries due to disabled buys
- [ ] Reset flag on profile change (already in Phase 3)

**Deliverables:**
- Forced exit tracking logic
- Buy disable mechanism
- Unit test: 2 forced losses → buys disabled
- Integration test: flag resets at 07:00

**Acceptance Criteria:**
- After 2 forced-loss exits in ASIA session, no new buys
- Sells/exits still function normally
- Flag clears when profile switches to USA_RSI

---

## Phase 8: Integration & Main Loop Update
**Goal:** Wire all components together in main loop  
**Time Estimate:** 2-3 hours  
**Risk Level:** High (integration complexity)

### 8.1 Main Loop Refactoring
**Files to modify:**
- `src/run.py`

**Tasks:**
- [ ] Load scheduler with config schedule
- [ ] On each tick:
  - Get active profile from scheduler
  - Detect profile change and reset session
  - Load profile-specific settings
  - Create strategy via factory
  - Execute strategy.evaluate()
  - Handle forced exit tracking
  - Update session counters
- [ ] Add profile info to all log events

**Main Loop Pseudocode:**
```python
def run_cycle(cycle_index):
    # 1. Determine active profile
    now = datetime.now(ZoneInfo("America/New_York"))
    active_profile_name = scheduler.get_active_profile(now)
    
    # 2. Detect profile change
    if active_profile_name != state.session.current_profile:
        state.session.reset(active_profile_name, now.timestamp())
        logger.log_event('PROFILE_SWITCH', ...)
    
    # 3. Load profile config
    profile_config = settings['profiles'][active_profile_name]
    
    # 4. Create strategy
    strategy = strategy_factory.create_strategy(profile_config)
    
    # 5. Get price & update RSI
    price = fetch_price(symbol)
    rsi_result = ma_rsi.update(symbol, price)
    
    # 6. Evaluate strategy
    decision = strategy.evaluate(symbol, rsi_result, price, state, now.timestamp())
    
    # 7. Execute decision
    if decision.action == 'enter':
        if not state.session.buys_disabled:
            execute_entry(...)
            state.session.plays_taken += 1
    
    elif decision.action == 'exit':
        execute_exit(...)
        if decision.is_forced_exit:
            track_forced_exit(...)
    
    # 8. Save state
    state_mgr.save(state)
```

**Deliverables:**
- Refactored main loop with profile switching
- All components integrated
- Comprehensive logging

**Acceptance Criteria:**
- Bot switches profiles at correct times
- Each tick uses active profile's settings
- Session state updates correctly
- All safety mechanisms work

---

## Phase 9: Testing & Validation
**Goal:** Comprehensive testing of all features  
**Time Estimate:** 3-4 hours  
**Risk Level:** Medium

### 9.1 Unit Tests
**Files to create:**
- `scripts/test_scheduler.py`
- `scripts/test_session_state.py`
- `scripts/test_strategy_mean_reversion.py`
- `scripts/test_strategy_rsi_scalp.py`
- `scripts/test_forced_exit_logic.py`

**Test Coverage:**
- [ ] Scheduler: time windows, DST, midnight crossing
- [ ] Session state: reset on profile change
- [ ] ASIA_MR: entry conditions, forced exits, buy disable
- [ ] USA_RSI: consecutive RSI, USD profit targets
- [ ] PnL calculation: gross, fees, net
- [ ] Integration: full cycle with profile switching

### 9.2 Dry-Run Testing
**Tasks:**
- [ ] Run bot for 24-hour simulation covering both profiles
- [ ] Verify profile switches at 07:00 and 22:00
- [ ] Simulate forced exits and verify buy disable
- [ ] Verify USD profit target hits
- [ ] Check all log outputs

**Test Scenarios:**
```python
# Scenario 1: ASIA session with 2 forced losses
# Expected: Buys disabled until 07:00

# Scenario 2: USA session with $0.35 profit
# Expected: Exit at 10 min mark

# Scenario 3: Profile switch mid-position
# Expected: Existing position handled by new profile's exit logic

# Scenario 4: Max plays limit (3) in ASIA
# Expected: No 4th entry until next ASIA session
```

**Deliverables:**
- Full test suite
- Test report documenting all scenarios
- Bug fixes for any issues found

**Acceptance Criteria:**
- All unit tests pass
- 24-hour dry-run completes without errors
- Profile switches work correctly
- All safety mechanisms triggered correctly

---

## Phase 10: Documentation & Deployment
**Goal:** Document new features and prepare for production  
**Time Estimate:** 1-2 hours  
**Risk Level:** Low

### 10.1 Documentation
**Files to create:**
- `STRATEGY_ROTATION_GUIDE.md`
- Update `SYSTEM_STATUS.md`

**Documentation Topics:**
- [ ] How schedule/profile system works
- [ ] Profile configuration reference
- [ ] ASIA_MR strategy details
- [ ] USA_RSI strategy details
- [ ] Session state management
- [ ] Troubleshooting guide

### 10.2 Configuration Templates
**Files to create:**
- `config/settings.template.json` (with comments)
- `config/settings.asia_only.json` (for testing single profile)
- `config/settings.usa_only.json`

**Deliverables:**
- Complete documentation
- Configuration templates
- Migration guide from old settings.json

**Acceptance Criteria:**
- User can understand and modify settings
- Clear examples for common use cases
- Migration path documented

---

## Summary: Build Phases

| Phase | Component | Time | Risk | Blockers |
|-------|-----------|------|------|----------|
| 1 | Config Schema | 2-3h | Low | None |
| 2 | Scheduler | 2-3h | Med | Phase 1 |
| 3 | Session State | 2-4h | Med | Phase 1 |
| 4 | Strategy Factory | 3-4h | Med-High | None |
| 5 | ASIA_MR Strategy | 3-5h | High | Phase 4 |
| 6 | USA_RSI Strategy | 3-5h | High | Phase 4 |
| 7 | Forced Exit Logic | 2-3h | Med | Phase 3, 5 |
| 8 | Integration | 2-3h | High | All above |
| 9 | Testing | 3-4h | Med | Phase 8 |
| 10 | Documentation | 1-2h | Low | Phase 9 |

**Total Estimated Time:** 23-36 hours  
**Recommended Approach:** Implement phases sequentially  
**Critical Path:** 1 → 2 → 3 → 4 → 5/6 → 7 → 8 → 9 → 10

---

## Risk Mitigation

### High-Risk Areas:
1. **Timezone handling** (Phase 2)
   - Mitigation: Extensive unit tests for edge cases
   - Use Python's zoneinfo library (standard since 3.9)

2. **USD PnL calculation** (Phase 6)
   - Mitigation: Validate math with manual calculations
   - Test with known scenarios

3. **Strategy switching mid-position** (Phase 8)
   - Mitigation: Define clear handoff rules
   - Existing position continues with original profile's exit logic

### Medium-Risk Areas:
1. **Session state persistence**
   - Mitigation: Atomic saves, test state recovery

2. **Profile configuration validation**
   - Mitigation: Strict schema validation on startup

---

## Success Metrics

After implementation, verify:
- ✅ Bot runs for 24+ hours without crashes
- ✅ Profile switches occur at exact scheduled times
- ✅ ASIA session never exceeds 3 plays
- ✅ Buys disabled after 2 forced losses (ASIA)
- ✅ USA exits hit $0.35 target when possible
- ✅ All log events include profile context
- ✅ State persists correctly across restarts
- ✅ No regressions in existing functionality

---

## Next Steps

1. Review this plan and adjust time estimates based on your availability
2. Set up development branch: `feature/strategy-rotation`
3. Begin Phase 1: Configuration schema
4. Test each phase thoroughly before proceeding
5. Maintain backward compatibility where possible
6. Use feature flags if deploying incrementally

**Recommended Schedule:**
- Week 1: Phases 1-4 (foundation)
- Week 2: Phases 5-7 (strategy logic)
- Week 3: Phases 8-10 (integration & testing)
