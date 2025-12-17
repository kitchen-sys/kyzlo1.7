"""
Main integration and loop for the bot. Provides a one-shot dry-run cycle and a continuous loop.
"""
from pathlib import Path
import json
import time
from typing import Optional

from logger import BotLogger
from state import StateManager
from indicators_rsi import MultiAssetRSI
from strategy_rsi_mr import RSIMeanReversionStrategy
from routes import RouteBuilder, RouteScorer
from execution import DryRunExecutor, TradingInterface
from risk import RiskManager
from dex import JupiterClient
from candles import fetch_recent_closes
from wallet import SolanaWallet
from wallet_loader import load_wallet_config, format_wallet_info
from health import HealthChecker


CONFIG_DIR = Path('config')
DATA_DIR = Path('data')
LOG_DIR = DATA_DIR / 'logs'
STATE_PATH = DATA_DIR / 'state.json'


def load_json(path: Path, default=None):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def mock_quote_fn(route, amount):
    # deterministic simple quote used for dry-run
    hops = max(0, len(route) - 2)
    out = float(amount) * (1.0 - 0.001 * hops)
    return {'out_amount': out}


def main(dry_run: bool = True, one_shot: bool = True, max_cycles: Optional[int] = None):
    # load configs
    tokens_cfg = load_json(CONFIG_DIR / 'tokens.json', {}) or {}
    settings = load_json(CONFIG_DIR / 'settings.json', {}) or {}

    logger = BotLogger(LOG_DIR)
    state_mgr = StateManager(STATE_PATH)

    # Load wallet configuration
    keypair_path, wallet_pubkey = load_wallet_config(settings, root_dir=Path.cwd())
    print(f"Wallet config: {format_wallet_info(keypair_path, wallet_pubkey)}")
    
    # Initialize wallet
    wallet = None
    if keypair_path:
        wallet = SolanaWallet(keypair_path=keypair_path)
        wallet_pubkey = wallet.pubkey
        print(f"Wallet loaded with signing capability: {wallet_pubkey}")
    elif wallet_pubkey:
        wallet = SolanaWallet()  # Read-only mode
        print(f"Wallet in read-only mode: {wallet_pubkey}")
    else:
        # No wallet configured - use placeholder for dry-run
        wallet_pubkey = "11111111111111111111111111111111111111111111"
        wallet = SolanaWallet()
        print("Warning: No wallet configured. Using placeholder for dry-run mode.")

    # RSI manager and strategy
    ma_rsi = MultiAssetRSI(period=settings.get('indicator', {}).get('rsi_period', 21))
    strategy = RSIMeanReversionStrategy(settings)

    # route builder/scorer (not used heavily in dry-run)
    route_builder = RouteBuilder()
    route_scorer = RouteScorer(mock_quote_fn, prefer_fewer_hops_bps=settings.get('routing', {}).get('prefer_fewer_hops_if_within_bps', 5))

    # executor and trading interface
    if dry_run:
        executor = DryRunExecutor(mock_quote_fn)
    else:
        # In this workspace we avoid real execution; fallback to dry-run
        executor = DryRunExecutor(mock_quote_fn)

    token_map = {}
    for sym in tokens_cfg.get('tokens', []):
        token_map[sym] = {
            'mint': tokens_cfg.get('mints', {}).get(sym, sym),
            'decimals': tokens_cfg.get('decimals', {}).get(sym, 6)
        }

    trading = TradingInterface(executor, token_map)

    # risk manager
    risk = RiskManager(settings.get('risk', {}))

    # choose tradeable asset
    stables = set(tokens_cfg.get('stables', []))
    assets = [t for t in tokens_cfg.get('tokens', []) if t not in stables]
    if not assets:
        print('No tradeable assets found in config.')
        return
    symbol = assets[0]

    # prepare price sources
    period = settings.get('indicator', {}).get('rsi_period', 21)
    warmup = settings.get('indicator', {}).get('warmup_ticks', period * 3)
    jupiter = JupiterClient(wallet_pubkey, timeout=settings.get('execution', {}).get('timeout_seconds', 30), max_attempts=settings.get('execution', {}).get('max_attempts', 3), backoff_seconds=settings.get('execution', {}).get('backoff_seconds', [1,2,4]))
    last_prices: dict = {}

    # Initialize health checker for candle source monitoring
    health_checker = HealthChecker(settings=settings, logger=logger, helius_client=None, jupiter_client=jupiter)
    health_state = health_checker.force_check(time.time())  # initial health check
    print(f'Initial health check: active_candles_source={health_state.active_candles_source}, helius_ok={health_state.helius_ok}, jupiter_ok={health_state.jupiter_ok}')

    # Seed RSI with recent closes (phase 2) via Helius (preferred) then Jupiter fallback
    try:
        base_stable = settings.get('bot_identity', {}).get('base_stable', 'USDC')
        seed_count = max(warmup + 2, period + 5)
        helius_cfg = settings.get('helius', None)
        closes = fetch_recent_closes(symbol, base_stable, limit=seed_count, token_map=token_map, jupiter=jupiter, helius_cfg=helius_cfg, active_source=health_state.active_candles_source)
        if closes:
            for p in closes:
                ma_rsi.update(symbol, p)
            print(f'Seeded RSI for {symbol} with {len(closes)} closes')
    except Exception as e:
        print('Failed to seed RSI with recent closes:', e)

    def run_cycle(cycle_index: int = 0):
        nonlocal health_state
        
        # periodic health check at start of cycle
        health_state = health_checker.maybe_check(time.time())
        
        # fetch live price for symbol vs base stable
        base_stable = settings.get('bot_identity', {}).get('base_stable', 'USDC')
        base_info = token_map.get(base_stable, {})
        symbol_info = token_map.get(symbol, {})
        base_mint = base_info.get('mint')
        symbol_mint = symbol_info.get('mint')

        price = None
        try:
            if symbol_mint and base_mint:
                price = jupiter.get_price(symbol_mint, vs_mint=base_mint)
        except Exception as e:
            print('Price fetch error:', e)

        if price is None:
            # fallback to mock quote for a 1-unit price
            try:
                route = [base_mint or base_stable, symbol_mint or symbol]
                q = mock_quote_fn(route, 1.0)
                price = float(q.get('out_amount', 1.0))
            except Exception:
                price = last_prices.get(symbol, 100.0)

        last_prices[symbol] = price

        # update RSI with the latest price tick
        rsi_result = ma_rsi.update(symbol, price)

        # load state for strategy
        bot_state = state_mgr.load()
        state_dict = {
            'rsi_streams': {symbol: {'tick_count': warmup}},
            'position': {
                'in_position': bot_state.position.in_position,
                'entry_time': bot_state.position.entry_time,
                'entry_price': getattr(bot_state.position, 'entry_cost_base', 0)
            },
            'kill_switch': bot_state.kill_switch.active
        }

        # Evaluate strategy
        current_price = price
        decision = strategy.evaluate(symbol, rsi_result, current_price, state_dict, now_ts=time.time())

        print(f'[cycle {cycle_index}] Strategy decision:', decision)

        if decision.action == 'enter':
            base_stable = settings.get('bot_identity', {}).get('base_stable', 'USDC')
            amount = 10.0  # use fixed amount for dry-run
            print(f'[cycle {cycle_index}] Attempting dry-run buy {amount} {base_stable} -> {symbol}')
            sim = trading.buy(base_stable, symbol, amount)
            print(f'[cycle {cycle_index}] Simulated swap:', sim)
            # update state and save
            bot_state.position.in_position = True
            bot_state.position.entry_time = time.time()
            bot_state.position.entry_cost_base = amount
            # record estimated position amount in asset units (DryRunExecutor returns out_amount)
            try:
                pos_amount = getattr(sim, 'out_amount', None) if hasattr(sim, 'out_amount') else (sim.get('out_amount') if isinstance(sim, dict) else None)
            except Exception:
                pos_amount = None
            bot_state.position.position_qty = pos_amount
            bot_state.position.position_asset = symbol
            state_mgr.save(bot_state)
            logger.log_trade(action='BUY', base_stable=base_stable, asset=symbol, entry_time=bot_state.position.entry_time,
                             exit_time=None, entry_cost_base=amount, exit_base_out=None, pnl_pct=None,
                             path_used=[base_stable, symbol], attempts=1, tx_signature=None, status='DRY_RUN')
            print(f'[cycle {cycle_index}] State saved and trade logged')
        else:
            print(f'[cycle {cycle_index}] No trade executed; decision:', decision.reason)

    # main loop
    cycle = 0
    try:
        if one_shot:
            run_cycle(cycle)
            return

        while True:
            run_cycle(cycle)
            cycle += 1
            if max_cycles is not None and cycle >= int(max_cycles):
                print(f'Max cycles {max_cycles} reached, exiting')
                # before exiting, attempt to liquidate any open positions
                bot_state = state_mgr.load()
                if getattr(bot_state.position, 'in_position', False):
                    asset = getattr(bot_state.position, 'position_asset', None)
                    if asset:
                        print('Max-cycles exit: liquidating position in', asset)
                        try:
                            base_stable = settings.get('bot_identity', {}).get('base_stable', 'USDC')
                            amt = getattr(bot_state.position, 'position_qty', None)
                            if amt is None:
                                # fallback: use entry_cost_base as approximate base amount and let sell simulate
                                amt = getattr(bot_state.position, 'entry_cost_base', 0.0)
                            sell_res = trading.sell_all(asset, base_stable, amt)
                            print('Sell-all result:', sell_res)
                            bot_state.position.in_position = False
                            bot_state.position.exit_time = time.time()
                            state_mgr.save(bot_state)
                            exit_base_out = None
                            if isinstance(sell_res, dict):
                                exit_base_out = sell_res.get('base_out') or sell_res.get('out_amount')
                            elif hasattr(sell_res, 'out_amount'):
                                exit_base_out = getattr(sell_res, 'out_amount')
                            logger.log_trade(action='SELL', base_stable=base_stable, asset=asset, entry_time=bot_state.position.entry_time, exit_time=bot_state.position.exit_time, entry_cost_base=getattr(bot_state.position, 'entry_cost_base', None), exit_base_out=exit_base_out, pnl_pct=None, path_used=[asset, base_stable], attempts=1, tx_signature=None, status='DRY_RUN_EXIT_SELL')
                        except Exception as e:
                            print('Error during sell_all on exit:', e)
                break
            sleep_s = int(settings.get('timing', {}).get('loop_sleep_seconds', 10))
            time.sleep(sleep_s)

    except KeyboardInterrupt:
        print('Interrupted, exiting gracefully')
        # on interrupt, attempt to liquidate positions
        try:
            bot_state = state_mgr.load()
            if getattr(bot_state.position, 'in_position', False):
                asset = getattr(bot_state.position, 'position_asset', None)
                if asset:
                    print('KeyboardInterrupt: liquidating position in', asset)
                    base_stable = settings.get('bot_identity', {}).get('base_stable', 'USDC')
                    amt = getattr(bot_state.position, 'position_qty', None)
                    if amt is None:
                        amt = getattr(bot_state.position, 'entry_cost_base', 0.0)
                    sell_res = trading.sell_all(asset, base_stable, amt)
                    print('Sell-all result:', sell_res)
                    bot_state.position.in_position = False
                    bot_state.position.exit_time = time.time()
                    state_mgr.save(bot_state)
                    exit_base_out = None
                    if isinstance(sell_res, dict):
                        exit_base_out = sell_res.get('base_out') or sell_res.get('out_amount')
                    elif hasattr(sell_res, 'out_amount'):
                        exit_base_out = getattr(sell_res, 'out_amount')
                    logger.log_trade(action='SELL', base_stable=base_stable, asset=asset, entry_time=bot_state.position.entry_time, exit_time=bot_state.position.exit_time, entry_cost_base=getattr(bot_state.position, 'entry_cost_base', None), exit_base_out=exit_base_out, pnl_pct=None, path_used=[asset, base_stable], attempts=1, tx_signature=None, status='DRY_RUN_INTERRUPT')
        except Exception as e:
            print('Error during sell_all on interrupt:', e)


if __name__ == '__main__':
    main(dry_run=True, one_shot=True)


