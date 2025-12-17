#!/usr/bin/env python3
"""Simple validator for config/tokens.json and config/settings.json
Run: python scripts/validate_config.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / 'config' / 'tokens.json'
SETTINGS = ROOT / 'config' / 'settings.json'


def fail(msg: str):
    print('VALIDATION ERROR:', msg)
    sys.exit(2)


def main():
    if not TOKENS.exists():
        fail(f"Missing {TOKENS}")
    if not SETTINGS.exists():
        fail(f"Missing {SETTINGS}")

    tokens = json.loads(TOKENS.read_text())
    settings = json.loads(SETTINGS.read_text())

    # Basic checks
    if 'tokens' not in tokens or len(tokens['tokens']) != 8:
        fail('tokens.json must contain exactly 8 tokens')

    if set(tokens.get('stables', [])) != {'USDC', 'USDT'}:
        fail('stables must be exactly ["USDC","USDT"]')

    # decimals sanity
    for t in tokens['tokens']:
        if t not in tokens.get('decimals', {}):
            fail(f"Missing decimals for {t}")
        d = tokens['decimals'][t]
        if not isinstance(d, int) or not (0 <= d <= 18):
            fail(f"Invalid decimals for {t}: {d}")

    # settings checks
    tf = settings.get('timing', {}).get('timeframe_seconds')
    if tf not in (60, 300, 900, 3600):
        fail('timeframe_seconds must be one of 60,300,900,3600')

    rsi_period = settings.get('indicator', {}).get('rsi_period')
    warmup = settings.get('indicator', {}).get('warmup_ticks')
    if warmup != 3 * rsi_period:
        fail('warmup_ticks must equal 3 * rsi_period')

    exec_conf = settings.get('execution', {})
    if len(exec_conf.get('backoff_seconds', [])) != exec_conf.get('max_attempts'):
        fail('backoff_seconds length must equal max_attempts')

    tp1 = settings.get('exit', {}).get('tp1_pct')
    tp2 = settings.get('exit', {}).get('tp2_pct')
    if not (tp1 < tp2):
        fail('tp1_pct must be less than tp2_pct')

    if settings.get('exit', {}).get('tp1_window_seconds') >= settings.get('exit', {}).get('time_stop_seconds'):
        fail('tp1_window_seconds must be less than time_stop_seconds')

    print('OK')


if __name__ == '__main__':
    main()
