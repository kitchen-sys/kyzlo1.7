from __future__ import annotations
from pathlib import Path
import json
from typing import Optional, List, Dict, Any
from datetime import datetime


class BotLogger:
    """Structured JSONL logging with separate streams."""

    def __init__(self, log_dir: Path):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        # Ensure subfiles exist
        (self.log_dir / 'quotes.jsonl').touch(exist_ok=True)
        (self.log_dir / 'trades.jsonl').touch(exist_ok=True)
        (self.log_dir / 'events.jsonl').touch(exist_ok=True)
        (self.log_dir / 'errors.jsonl').touch(exist_ok=True)

    def _ts(self) -> str:
        return datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')

    def _append(self, path: Path, data: Dict[str, Any]) -> None:
        data['ts'] = data.get('ts', self._ts())
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(data, default=str) + '\n')

    def log_quote(self,
                  pair: str,
                  path: List[str],
                  hops: int,
                  expected_out: float,
                  min_out: float,
                  slippage_bps: float,
                  price_impact_bps: Optional[float] = None) -> None:
        record = {
            'pair': pair,
            'path': path,
            'hops': hops,
            'expected_out': expected_out,
            'min_out': min_out,
            'slippage_bps': slippage_bps,
            'price_impact_bps': price_impact_bps
        }
        self._append(self.log_dir / 'quotes.jsonl', record)

    def log_trade(self,
                  action: str,
                  base_stable: str,
                  asset: str,
                  entry_time: Optional[float],
                  exit_time: Optional[float],
                  entry_cost_base: float,
                  exit_base_out: Optional[float],
                  pnl_pct: Optional[float],
                  path_used: List[str],
                  attempts: int,
                  tx_signature: Optional[str],
                  status: str) -> None:
        record = {
            'action': action,
            'base_stable': base_stable,
            'asset': asset,
            'entry_time': entry_time,
            'exit_time': exit_time,
            'entry_cost_base': entry_cost_base,
            'exit_base_out': exit_base_out,
            'pnl_pct': pnl_pct,
            'path_used': path_used,
            'attempts': attempts,
            'tx_signature': tx_signature,
            'status': status
        }
        self._append(self.log_dir / 'trades.jsonl', record)

    def log_event(self,
                  event_type: str,
                  nav_base: Optional[float] = None,
                  reason: Optional[str] = None,
                  details: Optional[Dict[str, Any]] = None) -> None:
        record = {
            'event_type': event_type,
            'nav_base': nav_base,
            'reason': reason,
            'details': details
        }
        self._append(self.log_dir / 'events.jsonl', record)

    def log_error(self,
                  context: str,
                  attempt: Optional[int],
                  error_code: Optional[str],
                  error_message: str,
                  tx_signature: Optional[str] = None) -> None:
        record = {
            'context': context,
            'attempt': attempt,
            'error_code': error_code,
            'error_message': error_message,
            'tx_signature': tx_signature
        }
        self._append(self.log_dir / 'errors.jsonl', record)
