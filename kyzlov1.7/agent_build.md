agent_build.md — Health Checks + Runtime Fallback (Helius ↔ Jupiter)
Goal

Add explicit health checks for Helius OHLC and Jupiter plus a runtime candle-source fallback so the bot can reliably switch from Helius → Jupiter when Helius is failing, and optionally recover later.

Non-Goals

No strategy changes

No transaction signing work

No refactor of the whole run loop

No new monitoring stack (Prometheus, etc.)

Config (required)

Update settings.json to include:

"helius": {
  "ohlc_url": "https://api.helius.xyz/v0/ohlc",
  "api_key": ""
},
"data_sources": {
  "primary_candles": "helius",
  "fallback_candles": "jupiter",
  "healthcheck_interval_seconds": 60,
  "max_consecutive_source_failures": 3,
  "recovery_successes_to_restore": 2,
  "sticky_fallback": true
}


Defaults if data_sources missing:

interval=60

max_failures=3

recovery_successes=2

sticky_fallback=true

primary=helius, fallback=jupiter

Build Tasks
1) Add src/health.py

Implement:

HealthState (dataclass)

active_candles_source: str # "helius" or "jupiter"

helius_ok: bool

jupiter_ok: bool

consecutive_helius_failures: int

consecutive_jupiter_failures: int

consecutive_helius_successes: int # for recovery

last_check_ts: float

last_helius_latency_ms: int | None

last_jupiter_latency_ms: int | None

HealthChecker

init(args): settings, logger, helius_client, jupiter_client, optional time_fn

methods:

maybe_check(now_ts: float) -> HealthState (runs only if interval elapsed)

force_check(now_ts: float) -> HealthState

Probe implementations

probe_helius():

make minimal OHLC request (SOL/USDC or your “default probe pair”)

success: response parses AND returns >= 1 candle

measure latency ms

probe_jupiter():

use cheapest available call in your client (price preferred; quote acceptable)

success: valid numeric result

measure latency ms

Switch logic

Start active_candles_source = primary_candles

If active is helius and consecutive_helius_failures >= max_consecutive_source_failures:

switch to jupiter

log DATA_SOURCE_SWITCH

If sticky_fallback == false, allow recovery:

if active is jupiter and consecutive_helius_successes >= recovery_successes_to_restore:

switch back to helius

log DATA_SOURCE_RECOVERY

2) Wire into main loop

In your main tick loop (likely src/run.py / src/cli runner):

Instantiate HealthChecker once.

Every tick:

health_state = health_checker.maybe_check(now_ts)

Store health_state.active_candles_source somewhere accessible (local var is fine).

Use that to decide candle provider (next task).

3) Enforce active candle source in candle fetch

Where your bot fetches historical closes/candles (the place that currently chooses Helius vs Jupiter):

If health_state.active_candles_source == "helius" → use Helius OHLC

Else → use Jupiter fallback method

Important:

Do not switch sources ad-hoc inside fetch exceptions.

HealthChecker owns the switching decision (deterministic + logged).

4) Logging requirements (structured JSONL)

Emit events using your existing logger:

HEALTHCHECK_RESULT

fields:

source: "helius" | "jupiter"

ok: bool

latency_ms: int | null

error: str | null (sanitized)

consecutive_failures: int

active_candles_source: str

DATA_SOURCE_SWITCH

fields:

from: "helius"

to: "jupiter"

reason: "max_failures_exceeded"

helius_failures: int

ts: now

DATA_SOURCE_RECOVERY (only if sticky_fallback=false)

fields:

from: "jupiter"

to: "helius"

reason: "recovered"

helius_successes: int

ts: now

Tests (required)

Add unit tests (mock clients; no network):

Switch after N failures

Simulate Helius failing 3 times → active source becomes Jupiter.

Sticky fallback behavior

With sticky=true: even if Helius succeeds later, remain on Jupiter.

Recovery behavior

With sticky=false: after recovery_successes_to_restore Helius successes, switch back.

Interval respected

maybe_check() does not probe again before interval elapsed.

Acceptance Criteria

Bot logs healthcheck results periodically.

After consecutive Helius failures hit threshold, candles source switches to Jupiter and stays there (sticky default).

Candle fetching respects active_candles_source every tick.

Tests pass.

Deliverables (agent must output)

Unified diffs for all changed files

Any new file contents (health.py, tests)

Updated settings.json snippet (no real keys)