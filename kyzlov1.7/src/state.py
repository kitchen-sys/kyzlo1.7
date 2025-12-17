from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict
from pathlib import Path
import json
import time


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
    entry_price: Optional[float] = None
    entry_value_usd: Optional[float] = None


@dataclass
class SessionState:
    """
    Profile-specific session state that resets on profile change.
    
    Tracks counters and flags for the active trading session (profile window).
    """
    current_profile: str = ""
    session_start_ts: Optional[float] = None
    forced_loss_count: int = 0
    buys_disabled: bool = False
    plays_taken: int = 0
    forced_exits_this_session: int = 0
    consecutive_low_rsi_candles: int = 0
    
    def reset(self, new_profile: str, now_ts: Optional[float] = None) -> None:
        """Reset session state for a new profile."""
        if now_ts is None:
            now_ts = time.time()
        
        self.current_profile = new_profile
        self.session_start_ts = now_ts
        self.forced_loss_count = 0
        self.buys_disabled = False
        self.plays_taken = 0
        self.forced_exits_this_session = 0
        self.consecutive_low_rsi_candles = 0


@dataclass
class CounterState:
    consecutive_losses: int = 0
    consecutive_failures: int = 0
    daily_trade_count: int = 0
    daily_pnl_base: float = 0.0
    last_nav_base: float = 0.0
    last_nav_checkpoint: Optional[float] = None
    day_start_nav: float = 0.0


@dataclass
class KillSwitchState:
    active: bool = False
    reason: Optional[str] = None
    paused_until: Optional[float] = None


@dataclass
class BotState:
    base_stable: str = "USDC"
    global_tick_count: int = 0
    rsi_streams: Dict[str, RSIStreamState] = field(default_factory=dict)
    position: PositionState = field(default_factory=PositionState)
    session: SessionState = field(default_factory=SessionState)
    counters: CounterState = field(default_factory=CounterState)
    kill_switch: KillSwitchState = field(default_factory=KillSwitchState)


class StateManager:
    def __init__(self, state_path: Path):
        self.state_path = Path(state_path)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> BotState:
        if not self.state_path.exists():
            return BotState()
        try:
            with open(self.state_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            # Simple parsing into dataclasses
            state = BotState(
                base_stable=data.get('base_stable', 'USDC'),
                global_tick_count=data.get('global_tick_count', 0),
                rsi_streams={
                    k: RSIStreamState(**v) for k, v in data.get('rsi_streams', {}).items()
                },
                position=PositionState(**data.get('position', {})),
                session=SessionState(**data.get('session', {})),
                counters=CounterState(**data.get('counters', {})),
                kill_switch=KillSwitchState(**data.get('kill_switch', {}))
            )
            return state
        except Exception:
            # On parse error, return fresh state
            return BotState()

    def save(self, state: BotState) -> None:
        temp = self.state_path.with_suffix('.tmp')
        with open(temp, 'w', encoding='utf-8') as f:
            json.dump(asdict(state), f, indent=2)
        try:
            temp.replace(self.state_path)
        except Exception:
            temp.rename(self.state_path)

    def get_rsi_stream(self, symbol: str) -> RSIStreamState:
        state = self.load()
        if symbol in state.rsi_streams:
            return state.rsi_streams[symbol]
        stream = RSIStreamState(symbol=symbol)
        state.rsi_streams[symbol] = stream
        self.save(state)
        return stream

    def update_rsi_stream(self, symbol: str, stream: RSIStreamState) -> None:
        state = self.load()
        state.rsi_streams[symbol] = stream
        self.save(state)
