# Agent Build Spec: Scheduled Strategy Rotation (ASIA_MR ↔ USA_RSI)

## Objective
Upgrade the bot to support **time-of-day strategy rotation** using a single `settings.json` file that contains:
- One **schedule** defining active strategy windows in **America/New_York**
- Two **profiles** containing strategy-dependent parameters:
  - `ASIA_MR` (overnight mean reversion, conservative)
  - `USA_RSI` (daytime RSI scalping, profit-in-USD target)

This must be implemented with **minimal, reliable** changes to the current codebase.

---

## Current State (Assumption)
`settings.json` currently contains top-level blocks like:
- `bot_identity`, `timing`, `routing`, `execution`
- Single global `indicator`, `entry`, `exit`, `risk`

The runtime reads these and executes a single strategy loop.

---

## Target State
### A) Config schema upgrade
Keep these top-level blocks unchanged:
- `bot_identity`
- `timing`
- `routing`
- `execution`

Add:
- `schedule`
- `profiles`

Move strategy-dependent values into `profiles.<name>`:
- `indicator`
- `entry`
- `exit`
- `risk`
- `strategy.type`

### B) Runtime behavior upgrade
On every loop tick:
1. Determine active profile by `schedule` (NY time).
2. Use that profile’s `indicator/entry/exit/risk` for decisioning.
3. Maintain **session state** counters that reset when profile changes.

---

## Required Schedule
- Timezone: `America/New_York`
- **22:00 → 07:00** : `ASIA_MR`
- **07:00 → 22:00** : `USA_RSI`

Must handle windows crossing midnight (22:00 → 07:00).

---

## Strategy Requirements

### 1) ASIA_MR (22:00–07:00)
**Intent:** conservative mean reversion overnight, limited trades, strong kill-switching.

Requirements:
- Conservative sizing (implemented via a configurable scalar like `size_multiplier` or a position-sizing mode).
- **2–3 plays max** during the overnight session.
- “Force sell gives time for buy-in to rise”: longer patience windows than USA:
  - Longer soft patience window
  - Longer hard time stop
- If **two forced exits** that end with a **loss** occur during the Asia session:
  - **Disable new buys** until the profile switches at **07:00**.
  - Exits/sells must still function; monitoring continues.

Definitions:
- **Forced exit**: an exit triggered by `time_stop_seconds` *or* a dedicated force-sell timer.
- **Loss**: realized PnL **< 0** after fees estimate (fee model can be approximate but consistent).

### 2) USA_RSI (07:00–22:00)
**Intent:** RSI scalping during US active hours with a small absolute profit target.

Requirements:
- RSI period: **14**
- Entry: buy under **RSI 25**, but “slightly more conservative”:
  - Implement **either**:
    - RSI < 25 for **2 consecutive candles**, **or**
    - RSI crossed under 25 within last **N candles** (choose N reasonably, e.g., 3–5).
  - Document the method and make it configurable in the profile.
- Exit:
  - Target **$0.35 profit within 10 minutes**.
  - If not hit, **ride to 18 minutes** and **force sell**.
- Must compute PnL in USD (quote currency) to support absolute profit target.
  - If current exit logic is percent-based only, extend to support:
    - `profit_target_usd` (absolute)
    - optional percent targets remain supported

---

## Deliverables
1. **Updated `settings.json`** (final full file) including:
   - `schedule` and `profiles` as described
   - Reasonable default values matching the user’s intent

2. **Patch-style diffs** (unified diff) for code changes:
   - Config loading/parsing: schedule + profiles
   - Active profile selection per tick (zone-aware time)
   - Strategy dispatch: MR vs RSI selection by `strategy.type`
   - Session state:
     - forced-loss counter
     - buy-disabled flag until next profile
     - profile-change reset
   - Exit logic:
     - support for `$ profit_target_usd`
     - enforce 10 min window then 18 min force sell for USA
     - define forced exit events for Asia counting

3. Clear inline comments and defensive checks.

---

## Implementation Notes (Engineering Guidance)

### Config parsing
- Add schema validation with descriptive errors:
  - Overlapping windows
  - Missing profiles referenced by schedule
  - Invalid time strings
  - Empty profiles
- Prefer `zoneinfo.ZoneInfo("America/New_York")` (Python 3.9+).

### Active profile selection
- Evaluate on each loop tick using NY local time.
- Correctly handle midnight-wrap windows:
  - If `from <= to`: normal same-day window
  - If `from > to`: window spans midnight (active if time >= from OR time < to)

### Session state
Introduce a small struct/class, e.g.:

- `current_profile: str`
- `forced_loss_count: int`
- `buys_disabled: bool`
- `plays_taken: int`
- `session_start_ts: datetime` (optional)

Reset on profile change:
- `forced_loss_count = 0`
- `buys_disabled = False`
- `plays_taken = 0`

Asia rule:
- if `forced_exit` and `realized_pnl_usd < 0`: `forced_loss_count += 1`
- if `forced_loss_count >= 2`: `buys_disabled = True` until profile changes

Plays cap:
- Enforce `plays_taken <= max_plays_per_session`
- “Play” increments when a new position is opened (entry fill confirmed).

### PnL computation
To support `profit_target_usd`:
- Capture `entry_value_usd` at entry fill (qty * entry_price)
- On tick, compute `mark_value_usd` (qty * current_price)
- `gross_pnl = mark - entry`
- `fees_estimate = fee_bps * (entry_value + mark_value)` (or a simpler consistent model)
- `net_pnl = gross_pnl - fees_estimate`

When the position closes, compute realized PnL similarly based on execution prices.

### Exit triggers
USA_RSI:
- If `net_pnl >= profit_target_usd` AND `age_seconds <= profit_window_seconds`: exit (take profit)
- Else if `age_seconds >= hard_force_sell_seconds`: exit (forced)
- Else continue (optionally allow trailing)

Asia_MR:
- Keep patience windows longer and allow reversion time.
- Ensure forced exit events are flagged for the loss counter.

---

## Acceptance Criteria (Must Pass)
- Bot switches profiles automatically at **07:00** and **22:00 NY time** without restart.
- Each tick uses parameters from the active profile only.
- Asia session:
  - max plays enforced (2–3)
  - after 2 forced-loss exits, buys are disabled until 07:00
- USA session:
  - RSI(14) entry under 25 with conservative confirmation
  - exit aims for **$0.35** within 10 minutes; forced at 18 minutes
- No silent failures:
  - Misconfigured schedule produces explicit errors at startup.
- Existing behavior for routing/execution remains unchanged.

---

## Example `settings.json` (Reference Template)
> This is a template; you may tune numeric values but keep semantics.

```json
{
  "bot_identity": {
    "wallet_name": "walletA",
    "base_stable": "USDC",
    "keypair_path": "",
    "wallet_pubkey": ""
  },
  "timing": {
    "timeframe_seconds": 300,
    "loop_sleep_seconds": 10,
    "quote_refresh_seconds": 20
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
  "schedule": {
    "timezone": "America/New_York",
    "switches": [
      { "from": "22:00", "to": "07:00", "profile": "ASIA_MR" },
      { "from": "07:00", "to": "22:00", "profile": "USA_RSI" }
    ]
  },
  "profiles": {
    "ASIA_MR": {
      "strategy": { "type": "mean_reversion" },
      "indicator": {
        "rsi_period": 14,
        "warmup_ticks": 70
      },
      "entry": {
        "max_open_positions": 1,
        "min_expected_edge_bps": 10,
        "max_plays_per_session": 3,
        "position_size": {
          "mode": "conservative",
          "size_multiplier": 0.6
        },
        "mr": {
          "lookback_ticks": 36,
          "min_deviation_bps": 45,
          "confirm_reversion_ticks": 2
        }
      },
      "exit": {
        "profit_targets_pct": [0.0015, 0.0022],
        "tp1_window_seconds": 2400,
        "time_stop_seconds": 4800,
        "forced_exit_counts_as_forced": true
      },
      "risk": {
        "max_consecutive_losses": 2,
        "max_consecutive_failures": 3,
        "daily_max_drawdown_pct": 5.0,
        "pause_seconds_on_trip": 3600,
        "max_trade_count_per_day": 12,
        "disable_buys_until_profile_change_after_forced_loss_count": 2
      }
    },
    "USA_RSI": {
      "strategy": { "type": "rsi_scalp" },
      "indicator": {
        "rsi_period": 14,
        "warmup_ticks": 42
      },
      "entry": {
        "entry_rsi": 25,
        "max_open_positions": 1,
        "min_expected_edge_bps": 8,
        "rsi_confirm": {
          "mode": "two_consecutive",
          "consecutive_ticks": 2
        }
      },
      "exit": {
        "profit_target_usd": 0.35,
        "profit_window_seconds": 600,
        "hard_force_sell_seconds": 1080
      },
      "risk": {
        "max_consecutive_losses": 3,
        "max_consecutive_failures": 3,
        "daily_max_drawdown_pct": 5.0,
        "pause_seconds_on_trip": 3600,
        "max_trade_count_per_day": 50
      }
    }
  }
}
```

---

## Output Format Required from the Coding Agent
When you implement, respond with:
1) `settings.json` full contents (final)
2) Unified diffs (```diff blocks) per file changed
3) Short explanation of:
   - profile selection logic
   - session state counters
   - forced-loss gating
   - USD PnL computation
